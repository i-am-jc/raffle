import hmac
import secrets
from functools import wraps

from authlib.integrations.flask_client import OAuth
from flask import (Blueprint, abort, current_app, jsonify, redirect, render_template,
                   request, session, url_for)

from admins import is_super_admin
from db import get_db

bp = Blueprint("auth", __name__)
oauth = OAuth()


def init_oauth(app):
    oauth.init_app(app)
    # Explicit endpoints rather than OIDC discovery, as in group_calendar (more reliable on App Runner).
    oauth.register(
        name="google",
        client_id=app.config["GOOGLE_CLIENT_ID"],
        client_secret=app.config["GOOGLE_CLIENT_SECRET"],
        authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
        access_token_url="https://oauth2.googleapis.com/token",
        client_kwargs={"scope": "openid email profile"},
        userinfo_endpoint="https://openidconnect.googleapis.com/v1/userinfo",
        jwks_uri="https://www.googleapis.com/oauth2/v3/certs",
    )


# ---- CSRF -----------------------------------------------------------------

def csrf_token() -> str:
    if "csrf" not in session:
        session["csrf"] = secrets.token_urlsafe(32)
    return session["csrf"]


def check_csrf():
    """Registered as before_request: every state-changing request needs the session token."""
    if request.method in ("GET", "HEAD", "OPTIONS"):
        return
    sent = request.headers.get("X-CSRF-Token") or request.form.get("csrf_token", "")
    if not hmac.compare_digest(sent, session.get("csrf", "")):
        abort(400, "Bad CSRF token")


# ---- Current user ---------------------------------------------------------

def current_user():
    """Dict for the signed-in user (with is_admin / is_super), or None."""
    info = session.get("user")
    if not info:
        return None
    email = info["email"]
    super_admin = is_super_admin(email)
    row = get_db().execute("SELECT role, status FROM users WHERE email = ?", (email,)).fetchone()
    db_admin = bool(row and row["role"] == "admin" and row["status"] == "active")
    return {**info, "is_super": super_admin, "is_admin": super_admin or db_admin}


def require_admin(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        user = current_user()
        if not user:
            if request.accept_mimetypes.best == "application/json" or request.path.startswith("/admin/api"):
                return jsonify(error="Sign in required"), 401
            return redirect(url_for("auth.login"))
        if not user["is_admin"]:
            abort(403)
        return view(*args, **kwargs)
    return wrapped


def _record_login(email, name, picture):
    db = get_db()
    db.execute(
        "INSERT INTO users (email, name, picture, last_login) VALUES (?, ?, ?, CURRENT_TIMESTAMP) "
        "ON CONFLICT(email) DO UPDATE SET name = excluded.name, picture = excluded.picture, "
        "last_login = CURRENT_TIMESTAMP",
        (email, name, picture),
    )
    db.commit()


def _sign_in(email, name, picture):
    email = email.strip().lower()
    _record_login(email, name, picture)
    session.clear()
    session["user"] = {"email": email, "name": name or email, "picture": picture}
    csrf_token()


# ---- Routes ---------------------------------------------------------------

def _redirect_uri():
    scheme = request.headers.get("X-Forwarded-Proto", request.scheme)
    return url_for("auth.callback", _external=True, _scheme=scheme)


@bp.get("/login")
def login():
    if current_app.config["DEBUG"] and current_app.config["SKIP_GOOGLE_AUTH"]:
        return render_template("login.html", dev=True)
    return oauth.google.authorize_redirect(_redirect_uri())


@bp.post("/dev-login")
def dev_login():
    if not (current_app.config["DEBUG"] and current_app.config["SKIP_GOOGLE_AUTH"]):
        abort(404)
    email = request.form.get("email", "").strip()
    if not email:
        abort(400)
    _sign_in(email, email.split("@")[0], None)
    return redirect(url_for("admin.dashboard"))


@bp.get("/auth/callback")
def callback():
    try:
        token = oauth.google.authorize_access_token()
    except Exception:
        current_app.logger.exception("Google auth failed")
        return redirect(url_for("auth.login"))
    info = token.get("userinfo") or {}
    email = info.get("email")
    if not email or not info.get("email_verified"):
        abort(403, "Google account email is not verified")
    _sign_in(email, info.get("name"), info.get("picture"))
    return redirect(url_for("admin.dashboard") if current_user()["is_admin"] else url_for("public.landing"))


@bp.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("public.landing"))
