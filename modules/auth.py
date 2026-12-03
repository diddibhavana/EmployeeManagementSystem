"""Admin authentication, bcrypt password hashing, session guards, and CSRF helpers."""

import hmac
import secrets
from functools import wraps
from typing import Optional

import bcrypt
import pymysql
from flask import flash, redirect, request, session, url_for

from database import get_connection


def hash_password(plain_password: str) -> str:
    """Hash a plaintext password using bcrypt with an auto-generated salt."""
    if not plain_password:
        raise ValueError("Password cannot be empty.")
    hashed = bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt())
    return hashed.decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    if not plain_password or not password_hash:
        return False
    try:
        return bcrypt.checkpw(
            plain_password.encode("utf-8"),
            password_hash.encode("utf-8"),
        )
    except ValueError:
        return False


def get_admin_by_username(username: str) -> Optional[dict]:
    """Fetch a single admin record by username using a parameterized query."""
    clean_username = (username or "").strip()
    if not clean_username:
        return None

    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT id, username, password_hash, created_at
                FROM admins
                WHERE username = %s
                """,
                (clean_username,),
            )
            return cursor.fetchone()
    finally:
        conn.close()


def admin_count() -> int:
    """Return the total number of admin accounts in the database."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) AS total FROM admins")
            row = cursor.fetchone()
            return int(row["total"]) if row else 0
    finally:
        conn.close()


def create_admin(username: str, plain_password: str) -> int:
    """Create a new admin account with a bcrypt-hashed password and return its ID."""
    clean_username = (username or "").strip()
    if len(clean_username) < 3 or len(clean_username) > 80:
        raise ValueError("Username must be between 3 and 80 characters.")
    if len(plain_password or "") < 8:
        raise ValueError("Password must be at least 8 characters long.")

    password_hash = hash_password(plain_password)
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO admins (username, password_hash)
                VALUES (%s, %s)
                """,
                (clean_username, password_hash),
            )
            new_id = cursor.lastrowid
        conn.commit()
        return int(new_id)
    except pymysql.IntegrityError as exc:
        conn.rollback()
        raise ValueError(f"Admin username '{clean_username}' already exists.") from exc
    finally:
        conn.close()


def authenticate_admin(username: str, plain_password: str) -> Optional[dict]:
    """Validate admin credentials and return sanitized admin details if valid."""
    admin = get_admin_by_username(username)
    if not admin:
        return None
    if not verify_password(plain_password, admin["password_hash"]):
        return None
    return {
        "id": admin["id"],
        "username": admin["username"],
    }


def login_admin_session(admin: dict) -> None:
    """Store authenticated admin details in the Flask session."""
    session.clear()
    session.permanent = True
    session["admin_id"] = admin["id"]
    session["admin_username"] = admin["username"]


def logout_admin_session() -> None:
    """Clear the current Flask session."""
    session.clear()


def login_required(view_func):
    """Decorator that restricts access to authenticated admin sessions."""

    @wraps(view_func)
    def wrapped_view(*args, **kwargs):
        if not session.get("admin_id"):
            flash("Please log in to access that page.", "warning")
            return redirect(url_for("login", next=request.path))
        return view_func(*args, **kwargs)

    return wrapped_view


def generate_csrf_token() -> str:
    """Return a per-session CSRF token, creating one if not already present."""
    token = session.get("_csrf_token")
    if not token:
        token = secrets.token_urlsafe(32)
        session["_csrf_token"] = token
    return token


def validate_csrf_token(submitted_token: Optional[str]) -> bool:
    """Compare a submitted CSRF token against the session token in constant time."""
    session_token = session.get("_csrf_token")
    if not session_token or not submitted_token:
        return False
    return hmac.compare_digest(str(session_token), str(submitted_token))
