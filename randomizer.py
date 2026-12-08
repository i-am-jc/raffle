"""Winner selection. The pick is made server-side; the browser only animates it."""
import secrets

_rng = secrets.SystemRandom()


def eligible(db, raffle_id: int):
    return db.execute(
        "SELECT * FROM entrants WHERE raffle_id = ? AND status = 'approved' AND won_round IS NULL",
        (raffle_id,),
    ).fetchall()


def shown_draw(db, raffle_id: int):
    return db.execute(
        "SELECT d.id, d.round, e.id AS entrant_id, e.first_name, e.last_name "
        "FROM draws d JOIN entrants e ON e.id = d.entrant_id "
        "WHERE d.raffle_id = ? AND d.status = 'shown' ORDER BY d.id DESC LIMIT 1",
        (raffle_id,),
    ).fetchone()


def next_round(db, raffle_id: int) -> int:
    row = db.execute(
        "SELECT COUNT(*) FROM draws WHERE raffle_id = ? AND status = 'confirmed'", (raffle_id,)
    ).fetchone()
    return row[0] + 1


def draw(db, raffle_id: int):
    """Pick a random eligible entrant and record it as 'shown'. None if the pool is empty."""
    pool = eligible(db, raffle_id)
    if not pool:
        return None
    # An unconfirmed earlier pick is superseded by a new draw.
    db.execute(
        "UPDATE draws SET status = 'discarded' WHERE raffle_id = ? AND status = 'shown'",
        (raffle_id,),
    )
    winner = _rng.choice(pool)
    round_no = next_round(db, raffle_id)
    cur = db.execute(
        "INSERT INTO draws (raffle_id, entrant_id, round) VALUES (?, ?, ?)",
        (raffle_id, winner["id"], round_no),
    )
    db.commit()
    return {
        "id": cur.lastrowid,
        "round": round_no,
        "entrant_id": winner["id"],
        "name": f"{winner['first_name']} {winner['last_name']}",
        "remaining": len(pool),
    }


def confirm(db, draw_id: int) -> bool:
    d = db.execute("SELECT * FROM draws WHERE id = ? AND status = 'shown'", (draw_id,)).fetchone()
    if not d:
        return False
    db.execute("UPDATE draws SET status = 'confirmed' WHERE id = ?", (draw_id,))
    db.execute("UPDATE entrants SET won_round = ? WHERE id = ?", (d["round"], d["entrant_id"]))
    db.commit()
    return True


def discard(db, draw_id: int) -> bool:
    cur = db.execute("UPDATE draws SET status = 'discarded' WHERE id = ? AND status = 'shown'", (draw_id,))
    db.commit()
    return cur.rowcount > 0


def past_winners(db, limit: int = 100):
    return db.execute(
        "SELECT r.name AS raffle, date(r.created_at) AS day, d.round, e.first_name, e.last_name "
        "FROM draws d JOIN entrants e ON e.id = d.entrant_id JOIN raffles r ON r.id = d.raffle_id "
        "WHERE d.status = 'confirmed' ORDER BY d.id DESC LIMIT ?",
        (limit,),
    ).fetchall()
