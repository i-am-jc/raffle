import secrets

from flask import Blueprint, jsonify, render_template, request

import randomizer
from admins import is_super_admin
from auth import csrf_token, current_user, require_admin
from db import get_db
from matching import find_similar
from public import MAX_NAME_LEN, clean_name

bp = Blueprint("admin", __name__, url_prefix="/admin")

MIN_SECONDS, MAX_SECONDS = 2, 30
# Draw-screen themes: id -> (label, swatch colours). The CSS for each lives in static/css/draw.css.
THEMES = {
    "classic": ("Classic", ("#6366f1", "#a855f7")),
    "christmas": ("Christmas", ("#c8102e", "#165b33")),
    "ocean": ("Ocean", ("#0ea5e9", "#0e7490")),
    "red": ("Crimson", ("#dc2626", "#7f1d1d")),
    "sun": ("Sunshine", ("#facc15", "#f59e0b")),
    "moss": ("Moss", ("#4d7c0f", "#14532d")),
}


def _open_raffle(db, raffle_id):
    return db.execute("SELECT * FROM raffles WHERE id = ? AND status = 'open'", (raffle_id,)).fetchone()


def _err(msg, code=400):
    return jsonify(error=msg), code


def _entrant_dict(row, others):
    similar = find_similar(
        row["first_name"], row["last_name"], [o for o in others if o["id"] != row["id"]]
    )
    return {
        "id": row["id"], "first": row["first_name"], "last": row["last_name"],
        "status": row["status"], "source": row["source"], "won_round": row["won_round"],
        "similar": similar,
    }


def _raffle_dict(db, raffle):
    rows = db.execute(
        "SELECT * FROM entrants WHERE raffle_id = ? AND status != 'rejected' "
        "ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE",
        (raffle["id"],),
    ).fetchall()
    shown = randomizer.shown_draw(db, raffle["id"])
    return {
        "id": raffle["id"], "name": raffle["name"], "code": raffle["code"],
        "animation_seconds": raffle["animation_seconds"], "theme": raffle["theme"],
        "entrants": [_entrant_dict(r, rows) for r in rows],
        "eligible": len(randomizer.eligible(db, raffle["id"])),
        "shown": shown and {
            "id": shown["id"], "round": shown["round"],
            "name": f"{shown['first_name']} {shown['last_name']}",
        },
    }


def _state(db):
    raffles = db.execute("SELECT * FROM raffles WHERE status = 'open' ORDER BY id").fetchall()
    users = db.execute("SELECT email, name, picture, role, status, last_login FROM users ORDER BY email").fetchall()
    return {
        "raffles": [_raffle_dict(db, r) for r in raffles],
        "users": [{**dict(u), "super": is_super_admin(u["email"])} for u in users],
        "themes": [{"id": k, "label": v[0], "colors": v[1]} for k, v in THEMES.items()],
        "winners": [dict(w) for w in randomizer.past_winners(db)],
    }


@bp.get("/")
@require_admin
def dashboard():
    return render_template("admin.html", user=current_user(), csrf=csrf_token())


@bp.get("/draw")
@require_admin
def draw_screen():
    return render_template("draw.html", csrf=csrf_token())


@bp.get("/api/state")
@require_admin
def state():
    return jsonify(_state(get_db()))


# ---- Raffle ---------------------------------------------------------------

@bp.post("/api/raffles")
@require_admin
def start_raffle():
    db = get_db()
    name = clean_name((request.get_json(silent=True) or {}).get("name")) or "Raffle"
    for _ in range(50):
        code = f"{secrets.randbelow(10000):04d}"
        if not db.execute("SELECT 1 FROM raffles WHERE code = ? AND status = 'open'", (code,)).fetchone():
            break
    else:
        return _err("Couldn't find a free code; close a raffle and retry.", 503)
    cur = db.execute(
        "INSERT INTO raffles (name, code, created_by) VALUES (?, ?, ?)",
        (name[:80], code, current_user()["email"]),
    )
    db.commit()
    return jsonify(_state(db) | {"created": cur.lastrowid})


@bp.post("/api/raffles/<int:raffle_id>/close")
@require_admin
def close_raffle(raffle_id):
    db = get_db()
    raffle = _open_raffle(db, raffle_id)
    if not raffle:
        return _err("No open raffle.", 404)
    db.execute("UPDATE draws SET status = 'discarded' WHERE raffle_id = ? AND status = 'shown'", (raffle["id"],))
    db.execute("UPDATE raffles SET status = 'closed', closed_at = CURRENT_TIMESTAMP WHERE id = ?", (raffle["id"],))
    db.commit()
    return jsonify(_state(db))


@bp.post("/api/raffles/<int:raffle_id>/settings")
@require_admin
def settings(raffle_id):
    db = get_db()
    raffle = _open_raffle(db, raffle_id)
    if not raffle:
        return _err("No open raffle.", 404)
    try:
        seconds = float((request.get_json(silent=True) or {}).get("animation_seconds"))
    except (TypeError, ValueError):
        return _err("animation_seconds must be a number.")
    if not MIN_SECONDS <= seconds <= MAX_SECONDS:
        return _err(f"Animation must be {MIN_SECONDS}-{MAX_SECONDS} seconds.")
    db.execute("UPDATE raffles SET animation_seconds = ? WHERE id = ?", (seconds, raffle["id"]))
    db.commit()
    return jsonify(_state(db))


@bp.post("/api/raffles/<int:raffle_id>/theme")
@require_admin
def set_theme(raffle_id):
    db = get_db()
    raffle = _open_raffle(db, raffle_id)
    if not raffle:
        return _err("No open raffle.", 404)
    theme = (request.get_json(silent=True) or {}).get("theme")
    if theme not in THEMES:
        return _err("Unknown theme.")
    db.execute("UPDATE raffles SET theme = ? WHERE id = ?", (theme, raffle["id"]))
    db.commit()
    return jsonify(_state(db))


# ---- Entrants -------------------------------------------------------------

def _names_from_request():
    data = request.get_json(silent=True) or {}
    first, last = clean_name(data.get("first")), clean_name(data.get("last"))
    if not first or not last or len(first) > MAX_NAME_LEN or len(last) > MAX_NAME_LEN:
        return None, None
    return first, last


@bp.post("/api/raffles/<int:raffle_id>/entrants")
@require_admin
def add_entrant(raffle_id):
    db = get_db()
    raffle = _open_raffle(db, raffle_id)
    if not raffle:
        return _err("Start a raffle first.", 404)
    first, last = _names_from_request()
    if not first:
        return _err("Enter a first and last name.")
    cur = db.execute(
        "INSERT INTO entrants (raffle_id, first_name, last_name, status, source) VALUES (?, ?, ?, 'approved', 'admin')",
        (raffle["id"], first, last),
    )
    db.commit()
    return jsonify(_state(db) | {"added": cur.lastrowid})


def _entrant_in_open_raffle(db, entrant_id):
    return db.execute(
        "SELECT e.* FROM entrants e JOIN raffles r ON r.id = e.raffle_id WHERE e.id = ? AND r.status = 'open'",
        (entrant_id,),
    ).fetchone()


@bp.put("/api/entrants/<int:entrant_id>")
@require_admin
def update_entrant(entrant_id):
    db = get_db()
    if not _entrant_in_open_raffle(db, entrant_id):
        return _err("Not found.", 404)
    first, last = _names_from_request()
    if not first:
        return _err("Enter a first and last name.")
    db.execute("UPDATE entrants SET first_name = ?, last_name = ? WHERE id = ?", (first, last, entrant_id))
    db.commit()
    return jsonify(_state(db))


@bp.delete("/api/entrants/<int:entrant_id>")
@require_admin
def delete_entrant(entrant_id):
    db = get_db()
    if not _entrant_in_open_raffle(db, entrant_id):
        return _err("Not found.", 404)
    db.execute("DELETE FROM entrants WHERE id = ?", (entrant_id,))
    db.commit()
    return jsonify(_state(db))


@bp.post("/api/entrants/<int:entrant_id>/<action>")
@require_admin
def moderate(entrant_id, action):
    if action not in ("approve", "reject"):
        return _err("Unknown action.", 404)
    db = get_db()
    if not _entrant_in_open_raffle(db, entrant_id):
        return _err("Not found.", 404)
    db.execute("UPDATE entrants SET status = ? WHERE id = ?", ("approved" if action == "approve" else "rejected", entrant_id))
    db.commit()
    return jsonify(_state(db))


# ---- Draw -----------------------------------------------------------------

@bp.post("/api/raffles/<int:raffle_id>/draw")
@require_admin
def draw(raffle_id):
    db = get_db()
    raffle = _open_raffle(db, raffle_id)
    if not raffle:
        return _err("Start a raffle first.", 404)
    picked = randomizer.draw(db, raffle["id"])
    if not picked:
        return _err("No eligible names left to draw.", 409)
    return jsonify(picked | {"animation_seconds": raffle["animation_seconds"]})


@bp.post("/api/draw/<int:draw_id>/<action>")
@require_admin
def resolve_draw(draw_id, action):
    db = get_db()
    if action == "confirm":
        ok = randomizer.confirm(db, draw_id)
    elif action == "discard":
        ok = randomizer.discard(db, draw_id)
    else:
        return _err("Unknown action.", 404)
    if not ok:
        return _err("That draw is no longer pending.", 409)
    return jsonify(_state(db))


# ---- Users ----------------------------------------------------------------

@bp.post("/api/users/role")
@require_admin
def set_role():
    data = request.get_json(silent=True) or {}
    email = (data.get("email") or "").strip().lower()
    role = data.get("role")
    if role not in ("admin", "user", "revoked"):
        return _err("Bad role.")
    if is_super_admin(email):
        return _err("Super-admins can't be changed.", 403)
    db = get_db()
    if not db.execute("SELECT 1 FROM users WHERE email = ?", (email,)).fetchone():
        return _err("Unknown user.", 404)
    if role == "revoked":
        db.execute("UPDATE users SET role = 'user', status = 'revoked' WHERE email = ?", (email,))
    else:
        db.execute("UPDATE users SET role = ?, status = 'active' WHERE email = ?", (role, email))
    db.commit()
    return jsonify(_state(db))
