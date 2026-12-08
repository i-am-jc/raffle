import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app import create_app  # noqa: E402
from admins import hash_email  # noqa: E402,F401


@pytest.fixture
def app(tmp_path):
    return create_app({
        "TESTING": True, "DEBUG": True, "SKIP_GOOGLE_AUTH": True, "SECRET_KEY": "test",
        "DATABASE_PATH": str(tmp_path / "t.db"), "SESSION_COOKIE_SECURE": False,
    })


class Client:
    """Test client that grabs a CSRF token and attaches it to JSON calls."""

    def __init__(self, app):
        self.c = app.test_client()
        self.c.get("/")
        with self.c.session_transaction() as s:
            self.token = s["csrf"]

    def login(self, email):
        r = self.c.post("/dev-login", data={"email": email, "csrf_token": self.token})
        with self.c.session_transaction() as s:  # login rotates the session, so refresh the token
            self.token = s["csrf"]
        return r

    def call(self, method, url, json=None):
        return getattr(self.c, method)(url, json=json, headers={"X-CSRF-Token": self.token})

    def post(self, url, json=None): return self.call("post", url, json)
    def put(self, url, json=None): return self.call("put", url, json)
    def delete(self, url): return self.call("delete", url)
    def get(self, url): return self.c.get(url)


@pytest.fixture
def anon(app): return Client(app)


@pytest.fixture
def admin(app):
    c = Client(app)
    c.login("joma29@gmail.com")
    return c


@pytest.fixture
def raffle(admin):
    return admin.post("/admin/api/raffle", {"name": "Test"}).get_json()["raffle"]
