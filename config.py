import os
import secrets

from dotenv import load_dotenv

load_dotenv()


def env_bool(name: str, default: bool = False) -> bool:
    return os.getenv(name, str(default)).strip().lower() in ("1", "true", "yes", "on")


class Config:
    DEBUG = env_bool("DEBUG")
    SECRET_KEY = os.getenv("SECRET_KEY") or secrets.token_hex(32)
    GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID")
    GOOGLE_CLIENT_SECRET = os.getenv("GOOGLE_CLIENT_SECRET")
    DATABASE_PATH = os.getenv("DATABASE_PATH", "data/raffle.db")
    SKIP_GOOGLE_AUTH = env_bool("SKIP_GOOGLE_AUTH")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    # Secure cookies need HTTPS (e.g. a TLS-terminating proxy). Set SESSION_COOKIE_SECURE=false for plain http.
    SESSION_COOKIE_SECURE = env_bool("SESSION_COOKIE_SECURE", not env_bool("DEBUG"))
