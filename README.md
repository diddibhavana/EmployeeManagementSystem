# Employee Management System

A modular, database-backed **Employee Management System** built with **Python**, **Flask**, **MySQL**, **Bootstrap 5**, and **bcrypt**.

## Features

- **Admin Authentication**: Secure login using `bcrypt` password hashing, Flask session management (`HttpOnly`, `SameSite=Lax`), CSRF protection on forms, and protected dashboard routes.
- **Admin Dashboard**: Displays total employees, department count, average employee salary, department breakdown, and the 5 most recently added employees.
- **Full Employee CRUD**: Add, view, search (by Employee ID, name, or department), filter by department, update, and delete employee records with a confirmation modal.
- **Server-Side Validation**: Validates email format and uniqueness, phone number format (7–15 digits), positive salary values, required text fields, and joining dates.
- **Security & Configuration**: Uses parameterized SQL queries throughout (`PyMySQL`) and loads all database and session secrets from environment variables (`.env`).

## Project Structure

```text
EmployeeManagementSystem/
├── app.py                  # Flask application factory, routes, and CLI commands
├── config.py               # Environment-based configuration
├── database.py             # MySQL connection, schema initialization, connectivity check
├── requirements.txt        # Python dependencies
├── .env.example            # Example environment variables template
├── .gitignore
├── README.md
├── modules/
│   ├── __init__.py
│   ├── auth.py             # bcrypt hashing, admin auth, session guards, CSRF helpers
│   ├── employee.py         # Parameterized SQL CRUD and dashboard queries
│   └── validation.py       # Input validation helpers
├── templates/
│   ├── base.html           # Shared sidebar & topbar admin layout
│   ├── login.html
│   ├── dashboard.html
│   ├── employees.html
│   ├── add_employee.html
│   └── edit_employee.html
└── static/
    ├── css/style.css
    └── js/script.js
```

## Setup & Installation

### 1. Create and Activate Virtual Environment

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure MySQL & Environment Variables

Create the database and a dedicated MySQL user (run via `sudo mysql` or an existing privileged MySQL client):

```sql
CREATE DATABASE IF NOT EXISTS employee_management
  CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

CREATE USER IF NOT EXISTS 'ems_user'@'localhost'
  IDENTIFIED BY 'replace_with_a_strong_password';
CREATE USER IF NOT EXISTS 'ems_user'@'127.0.0.1'
  IDENTIFIED BY 'replace_with_a_strong_password';

GRANT ALL PRIVILEGES ON employee_management.* TO 'ems_user'@'localhost';
GRANT ALL PRIVILEGES ON employee_management.* TO 'ems_user'@'127.0.0.1';
FLUSH PRIVILEGES;
```

Copy `.env.example` to `.env` and fill in your credentials and a random `SECRET_KEY`:

```bash
cp .env.example .env
```

### 3. Initialize Schema, Test Connectivity, and Create Admin User

```bash
flask --app app init-db
flask --app app test-db
flask --app app create-admin
```

### 4. Run the Application

```bash
flask --app app run --debug
```

Then open `http://127.0.0.1:5000` in your browser and sign in with your admin account.
