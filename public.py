import re
import time
from collections import defaultdict

from flask import (Blueprint, flash, jsonify, redirect, render_template, request,
                   session, url_for)

import randomizer
from auth import current_user
from db import get_db

bp = Blueprint("public", __name__)

MAX_ENTRANTS = 300  # per raffle, including pending, to blunt spam
MAX_NAME_LEN = 50
FAIL_LIMIT, FAIL_WINDOW = 10, 600  # wrong codes per IP per 10 minutes
_failures: dict[str, list[float]] = defaultdict(list)


def clean_name(value: str) -> str:
    return re.sub(r"\s+", " ", value or "").strip()


def sorted_names(db, raffle_id: int):
    return db.execute(
        "SELECT id, first_name, last_name FROM entrants WHERE raffle_id = ? AND status = 'approved' "
        "ORDER BY last_name COLLATE NOCASE, first_name COLLATE NOCASE",
        (raffle_id,),
    ).fetchall()


def _throttled(ip: str) -> bool:
    now = time.time()
    _failures[ip] = [t for t in _failures[ip] if now - t < FAIL_WINDOW]
    return len(_failures[ip]) >= FAIL_LIMIT


def _room_raffle():
    rid = session.get("room")
    if not rid:
        return None
    raffle = get_db().execute("SELECT * FROM raffles WHERE id = ? AND status = 'open'", (rid,)).fetchone()
    if not raffle:
        session.pop("room", None)
    return raffle


@bp.get("/")
def landing():
    return render_template("landing.html", winners=randomizer.past_winners(get_db()), user=current_user())


@bp.post("/join")
def join():
    ip = request.remote_addr or "?"
    if _throttled(ip):
        flash("Too many wrong codes. Try again in a few minutes.")
        return redirect(url_for("public.landing"))
    code = request.form.get("code", "").strip()
    raffle = None
    if re.fullmatch(r"\d{4}", code):
        raffle = get_db().execute("SELECT * FROM raffles WHERE code = ? AND status = 'open'", (code,)).fetchone()
    if not raffle:
        _failures[ip].append(time.time())
        flash("That code didn't match an open raffle.")
        return redirect(url_for("public.landing"))
    session["room"] = raffle["id"]
    return redirect(url_for("public.room"))


@bp.get("/room")
def room():
    raffle = _room_raffle()
    if not raffle:
        return redirect(url_for("public.landing"))
    return render_template("room.html", raffle=raffle, names=sorted_names(get_db(), raffle["id"]))


@bp.get("/room/names")
def room_names():
    raffle = _room_raffle()
    if not raffle:
        return jsonify(error="closed"), 404
    return jsonify(names=[
        {"first": n["first_name"], "last": n["last_name"]} for n in sorted_names(get_db(), raffle["id"])
    ])


@bp.post("/room/register")
def register():
    raffle = _room_raffle()
    if not raffle:
        return jsonify(error="This raffle is closed."), 404
    data = request.get_json(silent=True) or request.form
    first, last = clean_name(data.get("first")), clean_name(data.get("last"))
    if not first or not last or len(first) > MAX_NAME_LEN or len(last) > MAX_NAME_LEN:
        return jsonify(error="Enter a first and last name (max 50 characters each)."), 400
    db = get_db()
    count = db.execute("SELECT COUNT(*) FROM entrants WHERE raffle_id = ?", (raffle["id"],)).fetchone()[0]
    if count >= MAX_ENTRANTS:
        return jsonify(error="This raffle is full."), 400
    dup = db.execute(
        "SELECT 1 FROM entrants WHERE raffle_id = ? AND status != 'rejected' "
        "AND lower(first_name) = lower(?) AND lower(last_name) = lower(?)",
        (raffle["id"], first, last),
    ).fetchone()
    if dup:
        return jsonify(error="That name is already on the list or awaiting approval."), 409
    db.execute(
        "INSERT INTO entrants (raffle_id, first_name, last_name, status, source) VALUES (?, ?, ?, 'pending', 'self')",
        (raffle["id"], first, last),
    )
    db.commit()
    return jsonify(ok=True, message=f"Thanks {first}! Your name is awaiting approval.")
