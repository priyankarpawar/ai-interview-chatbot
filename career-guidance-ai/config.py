import os
from urllib.parse import quote_plus

from dotenv import load_dotenv

load_dotenv()


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class Config:
    """Base application configuration."""

    SECRET_KEY = os.getenv("SECRET_KEY") or os.urandom(32).hex()

    DB_USER = os.getenv("DB_USER", "root")
    DB_PASSWORD = os.getenv("DB_PASSWORD", "admin@123")
    DB_HOST = os.getenv("DB_HOST", "localhost")
    DB_PORT = os.getenv("DB_PORT", "3306")
    DB_NAME = os.getenv("DB_NAME", "career_guidance_ai")

    _DB_USER_ENCODED = quote_plus(DB_USER)
    _DB_PASSWORD_ENCODED = quote_plus(DB_PASSWORD)
    SQLALCHEMY_DATABASE_URI = os.getenv("DATABASE_URL") or (
        "mysql+pymysql://"
        f"{_DB_USER_ENCODED}:{_DB_PASSWORD_ENCODED}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
        "?charset=utf8mb4"
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = _as_bool(os.getenv("SESSION_COOKIE_SECURE"), False)
    REMEMBER_COOKIE_HTTPONLY = True
    REMEMBER_COOKIE_SECURE = _as_bool(os.getenv("REMEMBER_COOKIE_SECURE"), False)

    # Security controls
    CSRF_ENABLED = _as_bool(os.getenv("CSRF_ENABLED"), True)
    LOGIN_RATE_LIMIT_ATTEMPTS = int(os.getenv("LOGIN_RATE_LIMIT_ATTEMPTS", "20"))
    LOGIN_RATE_LIMIT_WINDOW_SECONDS = int(os.getenv("LOGIN_RATE_LIMIT_WINDOW_SECONDS", "300"))
    LOGIN_LOCKOUT_THRESHOLD = int(os.getenv("LOGIN_LOCKOUT_THRESHOLD", "5"))
    LOGIN_LOCKOUT_MINUTES = int(os.getenv("LOGIN_LOCKOUT_MINUTES", "15"))

    # Password reset
    PASSWORD_RESET_TOKEN_MINUTES = int(os.getenv("PASSWORD_RESET_TOKEN_MINUTES", "30"))

    # Email notifications
    MAIL_ENABLED = _as_bool(os.getenv("MAIL_ENABLED"), False)
    MAIL_SERVER = os.getenv("MAIL_SERVER", "")
    MAIL_PORT = int(os.getenv("MAIL_PORT", "587"))
    MAIL_USERNAME = os.getenv("MAIL_USERNAME", "")
    MAIL_PASSWORD = os.getenv("MAIL_PASSWORD", "")
    MAIL_USE_TLS = _as_bool(os.getenv("MAIL_USE_TLS"), True)
    MAIL_USE_SSL = _as_bool(os.getenv("MAIL_USE_SSL"), False)
    MAIL_SENDER = os.getenv("MAIL_SENDER", "noreply@career-guidance.local")
    ADMIN_NOTIFICATION_EMAIL = os.getenv("ADMIN_NOTIFICATION_EMAIL", "")

    # Async email queue
    EMAIL_QUEUE_AUTORUN = _as_bool(os.getenv("EMAIL_QUEUE_AUTORUN"), False)
    EMAIL_QUEUE_POLL_SECONDS = int(os.getenv("EMAIL_QUEUE_POLL_SECONDS", "30"))
    EMAIL_QUEUE_MAX_ATTEMPTS = int(os.getenv("EMAIL_QUEUE_MAX_ATTEMPTS", "3"))
    EMAIL_QUEUE_BASE_BACKOFF_SECONDS = int(os.getenv("EMAIL_QUEUE_BASE_BACKOFF_SECONDS", "30"))
    EMAIL_QUEUE_MAX_BACKOFF_SECONDS = int(os.getenv("EMAIL_QUEUE_MAX_BACKOFF_SECONDS", "3600"))
