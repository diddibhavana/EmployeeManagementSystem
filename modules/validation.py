"""Input validation helpers for employee records and forms."""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Callable, Optional

_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_PHONE_ALLOWED_CHARS_RE = re.compile(r"^[0-9+\-\s().]{7,20}$")


def validate_email(email: str) -> Optional[str]:
    """Return an error message if email is invalid, otherwise None."""
    if not email:
        return "Email address is required."
    if len(email) > 150:
        return "Email address must be 150 characters or fewer."
    if not _EMAIL_RE.match(email):
        return "Please enter a valid email address (e.g., name@example.com)."
    return None


def validate_phone(phone: str) -> Optional[str]:
    """Return an error message if phone number is invalid, otherwise None."""
    if not phone:
        return "Phone number is required."
    if not _PHONE_ALLOWED_CHARS_RE.match(phone):
        return "Phone number may only contain digits, spaces, +, -, (, ), and . (7-20 chars)."
    digits_only = re.sub(r"\D", "", phone)
    if not (7 <= len(digits_only) <= 15):
        return "Phone number must contain between 7 and 15 digits."
    return None


def validate_salary(raw_salary: str) -> tuple[Optional[Decimal], Optional[str]]:
    """Validate and parse a salary string into a two-decimal Decimal value."""
    if raw_salary is None or str(raw_salary).strip() == "":
        return None, "Salary is required."

    cleaned = str(raw_salary).strip().replace(",", "")
    try:
        amount = Decimal(cleaned)
    except InvalidOperation:
        return None, "Salary must be a valid number (e.g., 65000 or 65000.50)."

    if not amount.is_finite():
        return None, "Salary must be a finite number."
    if amount <= 0:
        return None, "Salary must be greater than zero."
    if amount > Decimal("9999999999.99"):
        return None, "Salary exceeds the maximum allowed value."

    return amount.quantize(Decimal("0.01")), None


def validate_joining_date(raw_date: str) -> tuple[Optional[date], Optional[str]]:
    """Validate and parse a YYYY-MM-DD joining date string."""
    if not raw_date or not raw_date.strip():
        return None, "Joining date is required."

    try:
        parsed = datetime.strptime(raw_date.strip(), "%Y-%m-%d").date()
    except ValueError:
        return None, "Joining date must be a valid date in YYYY-MM-DD format."

    if parsed.year < 1950 or parsed.year > 2100:
        return None, "Joining date year must be between 1950 and 2100."
    return parsed, None


def validate_employee_data(
    form_data: dict,
    email_exists_fn: Optional[Callable[[str, Optional[int]], bool]] = None,
    exclude_employee_id: Optional[int] = None,
) -> tuple[dict, dict[str, str]]:
    """Validate all employee form fields.

    Returns:
        (cleaned_data, errors) where errors maps field names to error messages.
    """
    errors: dict[str, str] = {}

    full_name = (form_data.get("full_name") or "").strip()
    email = (form_data.get("email") or "").strip().lower()
    phone = (form_data.get("phone") or "").strip()
    department = (form_data.get("department") or "").strip()
    job_position = (form_data.get("job_position") or "").strip()
    raw_salary = (form_data.get("salary") or "").strip()
    raw_joining_date = (form_data.get("joining_date") or "").strip()

    if not full_name:
        errors["full_name"] = "Full name is required."
    elif len(full_name) < 2 or len(full_name) > 120:
        errors["full_name"] = "Full name must be between 2 and 120 characters."

    email_err = validate_email(email)
    if email_err:
        errors["email"] = email_err
    elif email_exists_fn and email_exists_fn(email, exclude_employee_id):
        errors["email"] = "An employee with this email address already exists."

    phone_err = validate_phone(phone)
    if phone_err:
        errors["phone"] = phone_err

    if not department:
        errors["department"] = "Department is required."
    elif len(department) > 100:
        errors["department"] = "Department must be 100 characters or fewer."

    if not job_position:
        errors["job_position"] = "Job position is required."
    elif len(job_position) > 100:
        errors["job_position"] = "Job position must be 100 characters or fewer."

    salary_val, salary_err = validate_salary(raw_salary)
    if salary_err:
        errors["salary"] = salary_err

    date_val, date_err = validate_joining_date(raw_joining_date)
    if date_err:
        errors["joining_date"] = date_err

    cleaned = {
        "full_name": full_name,
        "email": email,
        "phone": phone,
        "department": department,
        "job_position": job_position,
        "salary": salary_val if salary_val is not None else raw_salary,
        "joining_date": date_val if date_val is not None else raw_joining_date,
    }
    return cleaned, errors
