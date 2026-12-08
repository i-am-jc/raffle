import randomizer
from db import get_db


def register(c, first, last):
    return c.post("/room/register", {"first": first, "last": last})


def join(c, code):
    return c.c.post("/join", data={"code": code, "csrf_token": c.token})


def test_admin_routes_require_admin(anon, app):
    assert anon.get("/admin/").status_code == 302
    assert anon.get("/admin/api/state").status_code == 401
    anon.login("random@example.com")
    assert anon.get("/admin/").status_code == 403
    assert anon.get("/admin/api/state").status_code == 403
    assert anon.post("/admin/api/draw").status_code == 403


def test_csrf_required(admin):
    r = admin.c.post("/admin/api/raffle", json={})
    assert r.status_code == 400


def test_join_register_approve_and_sorting(admin, raffle, app):
    from tests.conftest import Client
    guest = Client(app)
    assert join(guest, "xxxx").status_code == 302 and guest.get("/room").status_code == 302
    join(guest, raffle["code"])
    assert guest.get("/room").status_code == 200

    assert register(guest, "Bob", "Zimmer").status_code == 200
    assert register(guest, "bob", "zimmer").status_code == 409
    assert guest.get("/room/names").get_json()["names"] == []  # pending not shown

    admin.post("/admin/api/entrants", {"first": "Amy", "last": "Adams"})
    admin.post("/admin/api/entrants", {"first": "Carl", "last": "adams"})
    pend = [e for e in admin.get("/admin/api/state").get_json()["raffle"]["entrants"] if e["status"] == "pending"]
    assert len(pend) == 1
    admin.post(f"/admin/api/entrants/{pend[0]['id']}/approve")
    names = guest.get("/room/names").get_json()["names"]
    assert [(n["last"], n["first"]) for n in names] == [("Adams", "Amy"), ("adams", "Carl"), ("Zimmer", "Bob")]


def test_join_throttle(anon):
    for _ in range(10):
        join(anon, "0000")
    r = join(anon, "0000")
    assert r.status_code == 302


def test_draw_excludes_winners_and_ineligible(admin, raffle, app):
    for f, l in [("A", "One"), ("B", "Two"), ("C", "Three")]:
        admin.post("/admin/api/entrants", {"first": f, "last": l})
    from tests.conftest import Client
    guest = Client(app)
    join(guest, raffle["code"])
    register(guest, "Pending", "Person")  # never approved

    winners = []
    for _ in range(3):
        d = admin.post("/admin/api/draw").get_json()
        assert admin.post(f"/admin/api/draw/{d['id']}/confirm").status_code == 200
        winners.append(d["name"])
    assert sorted(winners) == ["A One", "B Two", "C Three"]
    assert admin.post("/admin/api/draw").status_code == 409  # pool exhausted

    pw = admin.get("/admin/api/state").get_json()["winners"]
    assert len(pw) == 3 and anon_landing_shows(app, "A")


def anon_landing_shows(app, first):
    return first in app.test_client().get("/").get_data(as_text=True)


def test_discarded_draw_stays_eligible(admin, raffle):
    admin.post("/admin/api/entrants", {"first": "Solo", "last": "Player"})
    d = admin.post("/admin/api/draw").get_json()
    admin.post(f"/admin/api/draw/{d['id']}/discard")
    assert admin.post("/admin/api/draw").get_json()["name"] == "Solo Player"


def test_draw_distribution_hits_everyone(app):
    with app.app_context():
        db = get_db()
        db.execute("INSERT INTO raffles (name, code) VALUES ('r', '1234')")
        for i in range(5):
            db.execute("INSERT INTO entrants (raffle_id, first_name, last_name, status) VALUES (1, ?, 'X', 'approved')", (f"n{i}",))
        db.commit()
        seen = {randomizer.draw(db, 1)["name"] for _ in range(200)}
    assert len(seen) == 5


def test_role_management(admin, app):
    from tests.conftest import Client
    other = Client(app)
    other.login("helper@example.com")
    assert other.get("/admin/api/state").status_code == 403
    assert admin.post("/admin/api/users/role", {"email": "helper@example.com", "role": "admin"}).status_code == 200
    assert other.get("/admin/api/state").status_code == 200
    assert admin.post("/admin/api/users/role", {"email": "helper@example.com", "role": "revoked"}).status_code == 200
    assert other.get("/admin/api/state").status_code == 403
    assert admin.post("/admin/api/users/role", {"email": "joma29@yahoo.com", "role": "revoked"}).status_code in (403, 404)


def test_animation_seconds_validation(admin, raffle):
    assert admin.post("/admin/api/raffle/settings", {"animation_seconds": 12}).status_code == 200
    assert admin.post("/admin/api/raffle/settings", {"animation_seconds": 500}).status_code == 400


def test_draw_screen_requires_admin(anon, admin):
    assert anon.get("/admin/draw").status_code in (302, 401, 403)
    r = admin.get("/admin/draw")
    assert r.status_code == 200 and b"draw.js" in r.data


def test_raffle_theme(admin, raffle):
    state = admin.post("/admin/api/raffle/theme", json={"theme": "ocean"}).get_json()
    assert state["raffle"]["theme"] == "ocean"
    assert admin.post("/admin/api/raffle/theme", json={"theme": "nope"}).status_code == 400
