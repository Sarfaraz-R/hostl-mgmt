# Smart Campus

Smart Campus Engineering College is a role-based Django campus management ERP with academic, student, faculty, fee, and library workflows.

## Features

- Secure email/username login and role-based dashboards
- Student and faculty administration
- Departments, courses, subjects, sections, classrooms, and timetables
- Subject attendance with duplicate-session protection
- Examinations, internal/external marks, grades, and published results
- Assignments, submissions, study materials, leave requests, notices, and events
- Fee records, payments, balances, statuses, and CSV exports
- Complete library catalog, book requests, issue/return transactions, overdue fines, and QR codes
- Responsive Bootstrap-like custom interface, dark mode, search, tables, and confirmations
- Audit records for important administrative actions

## Technology

- Python 3.12+ and Django 6
- SQLite locally; PostgreSQL in production
- Django Authentication and server-side role authorization
- Pillow and QR Code
- ReportLab support and CSV exports

## Project structure

```text
config/       Django configuration
campus/       users, departments, policy, announcements, leave, audit
academics/    subjects, timetables, attendance, exams, assignments
library/      books, copies, requests, issues, returns
finance/      fee records and payments
portal/       role dashboards, permissions, routes, and shared workflows
templates/    server-rendered UI
static/       CSS and JavaScript
media/        uploaded photographs and documents
```

## Quick start

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py runserver
```

Open `http://127.0.0.1:8000/`.

## Development demo accounts

These credentials are only for local demonstration and must be changed or removed in production.

| Role | Email | Password |
|---|---|---|
| Admin | admin@smartcampus.local | SmartCampus123! |
| Faculty | faculty@smartcampus.local | SmartCampus123! |
| Student | student@smartcampus.local | SmartCampus123! |
| Librarian | librarian@smartcampus.local | SmartCampus123! |

The existing SQLite database already contains realistic sample records. To restore demo accounts, use Django shell or run the demo setup command only on an empty database:

```bash
python manage.py seed_demo
```

## Environment variables

Copy `.env.example` and configure:

- `SECRET_KEY`: required outside DEBUG mode
- `DEBUG`: `1` for development
- `ALLOWED_HOSTS`: comma-separated host names
- `PGDATABASE`, `PGUSER`, `PGPASSWORD`, `PGHOST`, `PGPORT`: PostgreSQL settings
- `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`: optional SMTP settings
- `EMAIL_NOTICES`: set to `1` to enable optional notice emails

When `PGDATABASE` is unset, SQLite (`db.sqlite3`) is used.

## Database

```bash
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser
```

## Testing

```bash
python manage.py test
```

The test suite covers login, role access, student creation, book search, book request, issue, and return workflows.

## Deployment

1. Set `DEBUG=0` and a strong `SECRET_KEY`.
2. Configure PostgreSQL and migrate.
3. Configure an allowed host and HTTPS.
4. Configure SMTP only when real email delivery is required.
5. Run `python manage.py collectstatic`.
6. Serve the application through Gunicorn and a production reverse proxy.
7. Remove demo accounts or change all demo passwords.
8. Use persistent storage for `media/` and a supported backup strategy for PostgreSQL.
