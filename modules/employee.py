"""Database operations for employees and dashboard metrics."""

from decimal import Decimal
from typing import Optional

import pymysql

from database import get_connection


class DuplicateEmailError(ValueError):
    """Raised when attempting to store an email address that already exists."""


def _escape_like(value: str) -> str:
    """Escape SQL LIKE wildcard characters in user-supplied search terms."""
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def get_dashboard_stats() -> dict:
    """Fetch summary statistics and recent employees for the admin dashboard."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    COUNT(*) AS total_employees,
                    COUNT(DISTINCT department) AS department_count,
                    COALESCE(AVG(salary), 0) AS average_salary
                FROM employees
                """
            )
            totals = cursor.fetchone() or {}

            cursor.execute(
                """
                SELECT
                    employee_id,
                    full_name,
                    email,
                    phone,
                    department,
                    job_position,
                    salary,
                    joining_date,
                    created_at
                FROM employees
                ORDER BY created_at DESC, employee_id DESC
                LIMIT 5
                """
            )
            recent_employees = cursor.fetchall() or []

            cursor.execute(
                """
                SELECT
                    department,
                    COUNT(*) AS employee_count,
                    COALESCE(AVG(salary), 0) AS average_salary
                FROM employees
                GROUP BY department
                ORDER BY employee_count DESC, department ASC
                """
            )
            department_breakdown = cursor.fetchall() or []

        return {
            "total_employees": int(totals.get("total_employees") or 0),
            "department_count": int(totals.get("department_count") or 0),
            "average_salary": Decimal(str(totals.get("average_salary") or 0)).quantize(
                Decimal("0.01")
            ),
            "recent_employees": recent_employees,
            "department_breakdown": department_breakdown,
        }
    finally:
        conn.close()


def get_all_employees(
    search_query: str = "",
    department_filter: str = "",
) -> list[dict]:
    """Return all employees, optionally filtered by ID/name/department search and department."""
    clean_query = (search_query or "").strip()
    clean_dept = (department_filter or "").strip()

    conditions = []
    params: list = []

    if clean_query:
        like_term = f"%{_escape_like(clean_query.lower())}%"
        id_term = clean_query.lstrip("#")
        id_like_term = f"%{_escape_like(id_term)}%" if id_term else like_term
        conditions.append(
            "("
            "CAST(employee_id AS CHAR) LIKE %s "
            "OR LOWER(full_name) LIKE %s "
            "OR LOWER(department) LIKE %s"
            ")"
        )
        params.extend([id_like_term, like_term, like_term])

    if clean_dept:
        conditions.append("department = %s")
        params.append(clean_dept)

    where_clause = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                f"""
                SELECT
                    employee_id,
                    full_name,
                    email,
                    phone,
                    department,
                    job_position,
                    salary,
                    joining_date,
                    created_at,
                    updated_at
                FROM employees
                {where_clause}
                ORDER BY employee_id DESC
                """,
                tuple(params),
            )
            return cursor.fetchall() or []
    finally:
        conn.close()


def get_departments() -> list[str]:
    """Return a sorted list of distinct employee departments."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT DISTINCT department
                FROM employees
                ORDER BY department ASC
                """
            )
            rows = cursor.fetchall() or []
        return [row["department"] for row in rows if row.get("department")]
    finally:
        conn.close()


def get_employee_by_id(employee_id: int) -> Optional[dict]:
    """Fetch a single employee record by primary key."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                SELECT
                    employee_id,
                    full_name,
                    email,
                    phone,
                    department,
                    job_position,
                    salary,
                    joining_date,
                    created_at,
                    updated_at
                FROM employees
                WHERE employee_id = %s
                """,
                (employee_id,),
            )
            return cursor.fetchone()
    finally:
        conn.close()


def email_exists(email: str, exclude_employee_id: Optional[int] = None) -> bool:
    """Return True if an email address is already registered to an employee."""
    clean_email = (email or "").strip().lower()
    if not clean_email:
        return False

    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            if exclude_employee_id is not None:
                cursor.execute(
                    """
                    SELECT 1 AS found
                    FROM employees
                    WHERE LOWER(email) = %s AND employee_id != %s
                    LIMIT 1
                    """,
                    (clean_email, exclude_employee_id),
                )
            else:
                cursor.execute(
                    """
                    SELECT 1 AS found
                    FROM employees
                    WHERE LOWER(email) = %s
                    LIMIT 1
                    """,
                    (clean_email,),
                )
            return cursor.fetchone() is not None
    finally:
        conn.close()


def create_employee(data: dict) -> int:
    """Insert a new employee record and return its auto-generated employee_id."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                """
                INSERT INTO employees (
                    full_name,
                    email,
                    phone,
                    department,
                    job_position,
                    salary,
                    joining_date
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                """,
                (
                    data["full_name"],
                    data["email"].lower(),
                    data["phone"],
                    data["department"],
                    data["job_position"],
                    data["salary"],
                    data["joining_date"],
                ),
            )
            new_id = cursor.lastrowid
        conn.commit()
        return int(new_id)
    except pymysql.IntegrityError as exc:
        conn.rollback()
        raise DuplicateEmailError(
            "An employee with this email address already exists."
        ) from exc
    finally:
        conn.close()


def update_employee(employee_id: int, data: dict) -> bool:
    """Update an existing employee record. Returns False if employee does not exist."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT employee_id FROM employees WHERE employee_id = %s",
                (employee_id,),
            )
            if cursor.fetchone() is None:
                return False

            cursor.execute(
                """
                UPDATE employees
                SET
                    full_name = %s,
                    email = %s,
                    phone = %s,
                    department = %s,
                    job_position = %s,
                    salary = %s,
                    joining_date = %s
                WHERE employee_id = %s
                """,
                (
                    data["full_name"],
                    data["email"].lower(),
                    data["phone"],
                    data["department"],
                    data["job_position"],
                    data["salary"],
                    data["joining_date"],
                    employee_id,
                ),
            )
        conn.commit()
        return True
    except pymysql.IntegrityError as exc:
        conn.rollback()
        raise DuplicateEmailError(
            "An employee with this email address already exists."
        ) from exc
    finally:
        conn.close()


def delete_employee(employee_id: int) -> bool:
    """Delete an employee record by ID. Returns True if a record was removed."""
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "DELETE FROM employees WHERE employee_id = %s",
                (employee_id,),
            )
            deleted = cursor.rowcount > 0
        conn.commit()
        return deleted
    finally:
        conn.close()
