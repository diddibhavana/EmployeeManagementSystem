"""MySQL database connection, initialization, and schema helpers."""

import re
import pymysql
from pymysql.cursors import DictCursor
from config import Config

_VALID_DB_NAME_RE = re.compile(r"^[A-Za-z0-9_]+$")


def _validated_db_name() -> str:
    """Validate that the configured database name is a safe SQL identifier."""
    db_name = Config.DB_NAME
    if not db_name or not _VALID_DB_NAME_RE.match(db_name):
        raise ValueError(
            "Invalid DB_NAME configuration. Only letters, numbers, and underscores are allowed."
        )
    return db_name


def get_connection(include_db: bool = True) -> pymysql.connections.Connection:
    """Create and return a new MySQL connection using environment configuration."""
    if not Config.DB_USER:
        raise RuntimeError(
            "Database user (DB_USER) is not configured. Check your .env file."
        )

    params = {
        "host": Config.DB_HOST,
        "port": Config.DB_PORT,
        "user": Config.DB_USER,
        "password": Config.DB_PASSWORD,
        "charset": "utf8mb4",
        "cursorclass": DictCursor,
        "autocommit": False,
        "connect_timeout": 5,
    }
    if include_db:
        params["database"] = _validated_db_name()

    return pymysql.connect(**params)


def init_db() -> None:
    """Create the employee_management database (if permitted) and required tables."""
    db_name = _validated_db_name()

    # Attempt to create the database first if the user has CREATE privilege.
    try:
        conn = get_connection(include_db=False)
        try:
            with conn.cursor() as cursor:
                cursor.execute(
                    f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            conn.commit()
        finally:
            conn.close()
    except pymysql.MySQLError:
        # If the user only has privileges on the pre-created database, proceed directly.
        pass

    conn = get_connection(include_db=True)
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS admins (
                    id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    username VARCHAR(80) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS employees (
                    employee_id INT NOT NULL AUTO_INCREMENT PRIMARY KEY,
                    full_name VARCHAR(120) NOT NULL,
                    email VARCHAR(150) NOT NULL UNIQUE,
                    phone VARCHAR(20) NOT NULL,
                    department VARCHAR(100) NOT NULL,
                    job_position VARCHAR(100) NOT NULL,
                    salary DECIMAL(12, 2) NOT NULL,
                    joining_date DATE NOT NULL,
                    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
                        ON UPDATE CURRENT_TIMESTAMP
                ) ENGINE=InnoDB AUTO_INCREMENT=1001 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci
                """
            )
        conn.commit()
    finally:
        conn.close()


def test_connection() -> tuple[bool, str]:
    """Verify MySQL connectivity and return a (success, message) tuple."""
    try:
        conn = get_connection(include_db=True)
        try:
            with conn.cursor() as cursor:
                cursor.execute("SELECT 1 AS ok")
                row = cursor.fetchone()
                if row and row.get("ok") == 1:
                    return True, f"Connected to MySQL database '{Config.DB_NAME}' successfully."
                return False, "Unexpected response from MySQL connectivity check."
        finally:
            conn.close()
    except Exception as exc:
        return False, f"Database connection failed: {exc}"


if __name__ == "__main__":
    init_db()
    ok, msg = test_connection()
    print(msg)
    if not ok:
        raise SystemExit(1)
