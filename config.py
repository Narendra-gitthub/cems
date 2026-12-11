import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
IS_VERCEL = bool(os.environ.get("VERCEL") or os.environ.get("VERCEL_ENV"))

if IS_VERCEL:
    INSTANCE_DIR = "/tmp/cems_instance"
    UPLOAD_FOLDER = "/tmp/cems_uploads"
else:
    INSTANCE_DIR = os.path.join(BASE_DIR, "instance")
    UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "images", "posters", "uploads")


def _resolve_database_uri() -> str:
    raw_url = os.environ.get("DATABASE_URL", "").strip()
    if raw_url:
        if raw_url.startswith("postgres://"):
            return raw_url.replace("postgres://", "postgresql://", 1)
        return raw_url
    return f"sqlite:///{os.path.join(INSTANCE_DIR, 'cems.db')}"


class Config:
    """Application configuration for Campus Event Management System (CEMS)."""

    SECRET_KEY = os.environ.get("CEMS_SECRET_KEY", "cems-university-srs-dev-secret-key-2026")
    SQLALCHEMY_DATABASE_URI = _resolve_database_uri()
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ENGINE_OPTIONS = (
        {"connect_args": {"check_same_thread": False}}
        if SQLALCHEMY_DATABASE_URI.startswith("sqlite")
        else {"pool_pre_ping": True, "pool_recycle": 300}
    )

    # Session & Cookie Security
    REMEMBER_COOKIE_DURATION = timedelta(days=7)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"

    # File Upload Settings
    IS_VERCEL = IS_VERCEL
    UPLOAD_FOLDER = UPLOAD_FOLDER
    MAX_CONTENT_LENGTH = 5 * 1024 * 1024  # 5 MB limit
    ALLOWED_IMAGE_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif", "svg"}
