"""Application configuration loaded from environment variables."""

import os
from datetime import timedelta
from dotenv import load_dotenv

# Load environment variables from a local .env file if present.
load_dotenv()


class Config:
    """Base Flask and MySQL configuration."""

    # Flask session and security settings
    SECRET_KEY = os.environ.get("SECRET_KEY") or os.urandom(32).hex()
    DEBUG = (
        os.environ.get("FLASK_DEBUG", "").lower() in ("1", "true", "yes")
        or os.environ.get("FLASK_ENV", "").lower() == "development"
    )
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = (
        os.environ.get("SESSION_COOKIE_SECURE", "").lower() in ("1", "true", "yes")
    )
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)

    # MySQL database credentials read strictly from environment variables
    DB_HOST = os.environ.get("DB_HOST") or "127.0.0.1"
    DB_PORT = int(os.environ.get("DB_PORT") or 3306)
    DB_USER = os.environ.get("DB_USER", "")
    DB_PASSWORD = os.environ.get("DB_PASSWORD", "")
    DB_NAME = os.environ.get("DB_NAME") or "employee_management"
