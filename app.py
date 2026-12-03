"""Flask entry point, route handlers, and CLI commands for Employee Management System."""

import getpass
from urllib.parse import urlparse
import click
import pymysql
from flask import Flask, abort, flash, redirect, render_template, request, session, url_for

from config import Config
from database import init_db, test_connection
from modules.auth import (
    admin_count,
    authenticate_admin,
    create_admin,
    generate_csrf_token,
    login_admin_session,
    login_required,
    logout_admin_session,
    validate_csrf_token,
)
from modules.employee import (
    DuplicateEmailError,
    create_employee,
    delete_employee,
    email_exists,
    get_all_employees,
    get_dashboard_stats,
    get_departments,
    get_employee_by_id,
    update_employee,
)
from modules.validation import validate_employee_data


def _is_safe_redirect(target: str) -> bool:
    """Allow only relative internal redirect targets."""
    if not target or "\\" in target:
        return False
    parsed = urlparse(target)
    return parsed.scheme == "" and parsed.netloc == "" and target.startswith("/") and not target.startswith("//")


def _require_valid_csrf() -> None:
    """Abort with 400 Bad Request if a POST request lacks a valid CSRF token."""
    if not validate_csrf_token(request.form.get("csrf_token")):
        abort(400, description="Invalid or missing CSRF token. Please refresh and try again.")


def create_app(config_object=Config) -> Flask:
    """Application factory creating and configuring the Flask app."""
    app = Flask(__name__)
    app.config.from_object(config_object)

    @app.context_processor
    def inject_template_globals():
        return {
            "csrf_token": generate_csrf_token,
            "current_admin": session.get("admin_username"),
        }

    @app.route("/")
    def index():
        if session.get("admin_id"):
            return redirect(url_for("dashboard"))
        return redirect(url_for("login"))

    @app.route("/login", methods=["GET", "POST"])
    def login():
        if session.get("admin_id"):
            return redirect(url_for("dashboard"))

        username = ""
        if request.method == "POST":
            _require_valid_csrf()
            username = (request.form.get("username") or "").strip()
            password = request.form.get("password") or ""

            if not username or not password:
                flash("Please enter both username and password.", "danger")
                return render_template("login.html", username=username), 400

            try:
                admin = authenticate_admin(username, password)
            except (pymysql.MySQLError, RuntimeError):
                flash(
                    "Unable to connect to the database. Please verify your MySQL configuration.",
                    "danger",
                )
                return render_template("login.html", username=username), 500

            if admin is None:
                flash("Invalid username or password.", "danger")
                return render_template("login.html", username=username), 401

            login_admin_session(admin)
            flash(f"Welcome back, {admin['username']}!", "success")

            next_url = request.args.get("next", "")
            if _is_safe_redirect(next_url):
                return redirect(next_url)
            return redirect(url_for("dashboard"))

        setup_notice = None
        if request.method == "GET":
            try:
                if admin_count() == 0:
                    setup_notice = (
                        "No administrator account exists yet. Run "
                        "'flask --app app create-admin' in your terminal."
                    )
            except (pymysql.MySQLError, RuntimeError):
                setup_notice = (
                    "Database connection is not ready. Check your .env MySQL settings "
                    "and run 'flask --app app init-db'."
                )

        return render_template("login.html", username=username, setup_notice=setup_notice)

    @app.route("/logout", methods=["POST"])
    @login_required
    def logout():
        _require_valid_csrf()
        logout_admin_session()
        flash("You have been logged out successfully.", "info")
        return redirect(url_for("login"))

    @app.route("/dashboard")
    @login_required
    def dashboard():
        try:
            stats = get_dashboard_stats()
        except (pymysql.MySQLError, RuntimeError):
            flash("Failed to load dashboard metrics from the database.", "danger")
            stats = {
                "total_employees": 0,
                "department_count": 0,
                "average_salary": 0,
                "recent_employees": [],
                "department_breakdown": [],
            }
        return render_template("dashboard.html", stats=stats)

    @app.route("/employees")
    @login_required
    def employees():
        search_query = (request.args.get("q") or "").strip()
        department_filter = (request.args.get("department") or "").strip()

        try:
            employee_list = get_all_employees(
                search_query=search_query,
                department_filter=department_filter,
            )
            departments = get_departments()
        except (pymysql.MySQLError, RuntimeError):
            flash("Unable to retrieve employee records from the database.", "danger")
            employee_list = []
            departments = []

        return render_template(
            "employees.html",
            employees=employee_list,
            departments=departments,
            search_query=search_query,
            department_filter=department_filter,
        )

    @app.route("/employees/add", methods=["GET", "POST"])
    @login_required
    def add_employee():
        form_data = {}
        errors = {}

        if request.method == "POST":
            _require_valid_csrf()
            form_data = request.form.to_dict()

            try:
                cleaned, errors = validate_employee_data(
                    form_data,
                    email_exists_fn=email_exists,
                )
            except (pymysql.MySQLError, RuntimeError):
                flash("Database error while validating employee email uniqueness.", "danger")
                return render_template(
                    "add_employee.html", form_data=form_data, errors=errors
                ), 500

            if errors:
                flash("Please correct the highlighted errors below.", "danger")
                return render_template(
                    "add_employee.html", form_data=form_data, errors=errors
                ), 400

            try:
                new_id = create_employee(cleaned)
                flash(
                    f"Employee '{cleaned['full_name']}' (ID #{new_id}) added successfully.",
                    "success",
                )
                return redirect(url_for("employees"))
            except DuplicateEmailError as exc:
                errors["email"] = str(exc)
                flash(str(exc), "danger")
                return render_template(
                    "add_employee.html", form_data=form_data, errors=errors
                ), 400
            except (pymysql.MySQLError, RuntimeError):
                flash("Failed to save the employee record due to a database error.", "danger")
                return render_template(
                    "add_employee.html", form_data=form_data, errors=errors
                ), 500

        return render_template("add_employee.html", form_data=form_data, errors=errors)

    @app.route("/employees/edit/<int:employee_id>", methods=["GET", "POST"])
    @login_required
    def edit_employee(employee_id: int):
        try:
            employee = get_employee_by_id(employee_id)
        except (pymysql.MySQLError, RuntimeError):
            flash("Database error while loading the employee record.", "danger")
            return redirect(url_for("employees"))

        if employee is None:
            flash(f"Employee #{employee_id} was not found.", "warning")
            return redirect(url_for("employees"))

        errors = {}
        form_data = {
            "full_name": employee["full_name"],
            "email": employee["email"],
            "phone": employee["phone"],
            "department": employee["department"],
            "job_position": employee["job_position"],
            "salary": f"{employee['salary']:.2f}",
            "joining_date": str(employee["joining_date"]),
        }

        if request.method == "POST":
            _require_valid_csrf()
            form_data = request.form.to_dict()

            try:
                cleaned, errors = validate_employee_data(
                    form_data,
                    email_exists_fn=email_exists,
                    exclude_employee_id=employee_id,
                )
            except (pymysql.MySQLError, RuntimeError):
                flash("Database error while validating employee details.", "danger")
                return render_template(
                    "edit_employee.html",
                    employee=employee,
                    form_data=form_data,
                    errors=errors,
                ), 500

            if errors:
                flash("Please correct the highlighted errors below.", "danger")
                return render_template(
                    "edit_employee.html",
                    employee=employee,
                    form_data=form_data,
                    errors=errors,
                ), 400

            try:
                updated = update_employee(employee_id, cleaned)
                if not updated:
                    flash(f"Employee #{employee_id} no longer exists.", "warning")
                else:
                    flash(
                        f"Employee #{employee_id} ({cleaned['full_name']}) updated successfully.",
                        "success",
                    )
                return redirect(url_for("employees"))
            except DuplicateEmailError as exc:
                errors["email"] = str(exc)
                flash(str(exc), "danger")
                return render_template(
                    "edit_employee.html",
                    employee=employee,
                    form_data=form_data,
                    errors=errors,
                ), 400
            except (pymysql.MySQLError, RuntimeError):
                flash("Failed to update employee due to a database error.", "danger")
                return render_template(
                    "edit_employee.html",
                    employee=employee,
                    form_data=form_data,
                    errors=errors,
                ), 500

        return render_template(
            "edit_employee.html",
            employee=employee,
            form_data=form_data,
            errors=errors,
        )

    @app.route("/employees/delete/<int:employee_id>", methods=["POST"])
    @login_required
    def delete_employee_route(employee_id: int):
        _require_valid_csrf()
        try:
            deleted = delete_employee(employee_id)
        except (pymysql.MySQLError, RuntimeError):
            flash("Failed to delete employee due to a database error.", "danger")
            return redirect(url_for("employees"))

        if deleted:
            flash(f"Employee #{employee_id} deleted successfully.", "success")
        else:
            flash(f"Employee #{employee_id} was not found.", "warning")
        return redirect(url_for("employees"))

    @app.errorhandler(400)
    def bad_request_error(error):
        return (
            render_template(
                "error.html",
                status_code=400,
                error_title="Bad Request",
                error_message=getattr(error, "description", None)
                or "Your request could not be processed. Please go back and try again.",
            ),
            400,
        )

    @app.errorhandler(404)
    def not_found_error(_error):
        return (
            render_template(
                "error.html",
                status_code=404,
                error_title="Page Not Found",
                error_message="The page you requested does not exist.",
            ),
            404,
        )

    @app.errorhandler(405)
    def method_not_allowed_error(_error):
        return (
            render_template(
                "error.html",
                status_code=405,
                error_title="Method Not Allowed",
                error_message="That action must be submitted using the application buttons.",
            ),
            405,
        )

    @app.errorhandler(500)
    def internal_server_error(_error):
        return (
            render_template(
                "error.html",
                status_code=500,
                error_title="Internal Server Error",
                error_message="An unexpected error occurred. Please try again later.",
            ),
            500,
        )

    @app.cli.command("init-db")
    def init_db_command():
        """Create the database and tables."""
        init_db()
        click.echo("Database schema initialized successfully.")

    @app.cli.command("test-db")
    def test_db_command():
        """Test MySQL connectivity."""
        ok, message = test_connection()
        click.echo(message)
        if not ok:
            raise SystemExit(1)

    @app.cli.command("create-admin")
    @click.option("--username", prompt="Admin username", help="Username for the new admin.")
    def create_admin_command(username: str):
        """Create an admin account securely with a prompted password."""
        password = getpass.getpass("Admin password (min 8 chars): ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            raise click.ClickException("Passwords do not match.")
        try:
            admin_id = create_admin(username, password)
        except Exception as exc:
            raise click.ClickException(str(exc)) from exc
        click.echo(f"Admin '{username}' created with ID {admin_id}.")

    return app


app = create_app()


if __name__ == "__main__":
    app.run(debug=app.config.get("DEBUG", False))
