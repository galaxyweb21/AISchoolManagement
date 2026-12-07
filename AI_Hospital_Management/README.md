# AI Hospital Management System

A Django-based hospital management platform with role-based clinical workflows
(patients, appointments, encounters, prescriptions, labs, pharmacy, billing,
inpatient beds) and an AI assistant layer with human-in-the-loop approval for
clinical suggestions.

## Stack

- **Backend:** Django 4.2 + Django REST Framework
- **DB:** PostgreSQL (SQLite is not supported by `settings.py` as shipped)
- **Async/scheduled work:** Celery + Redis + django-celery-beat
- **AI providers:** OpenAI, Anthropic, or Groq (pluggable via `AIModelConfig`)
- **Payments:** Stripe Checkout
- **SMS:** Twilio · **Email:** SMTP (console backend in dev)
- **PDF generation:** WeasyPrint / xhtml2pdf / ReportLab
- **API docs:** drf-spectacular (OpenAPI schema + Swagger/Redoc UI)

## Quick start (local, without Docker)

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env          # fill in DB creds at minimum
createdb ai_hms               # or point DB_* vars at an existing Postgres DB

python manage.py makemigrations inpatient   # see note below
python manage.py migrate
python manage.py createsuperuser
python manage.py seed_demo                  # optional: sample data
python manage.py runserver
```

Then visit `http://127.0.0.1:8000/`. API docs live at `/api/docs/` (Swagger)
and `/api/redoc/`.

**Note on the `inpatient` app:** its migrations are intentionally not
committed. Run `python manage.py makemigrations inpatient` once locally so
the migration file is generated and verified against your actual Django
version, then commit it. This avoids shipping a hand-written migration that
was never executed against a real database.

### Background workers (needed for AI request logging at scale, reminders, notifications)

```bash
celery -A AI_Hospital_Management worker -l info
celery -A AI_Hospital_Management beat -l info    # periodic tasks, e.g. appointment reminders
```

Without Redis running, the app still works — the cache layer falls back to
an in-process cache and Celery tasks can be run eagerly for dev.

## Quick start (Docker)

```bash
cp .env.example .env.production   # fill in real secrets; DEBUG=False
docker compose up --build
```

This brings up Postgres, Redis, the Django app (via Gunicorn), a Celery
worker, and Celery beat. Static files are collected and migrations run
automatically on container start.

## Running tests

```bash
python manage.py test
```

Covers: role-based permission gating, appointment double-booking
prevention, inpatient bed occupancy lifecycle (admit/discharge/re-use),
pharmacy stock deduction on dispense, and the AI agent's rate limiting /
caching / retry behavior (all mocked — no real API calls or cost).

## What's in each app

| App | Responsibility |
|---|---|
| `accounts` | Custom `User` model with roles (Admin/Doctor/Nurse/Receptionist/Pharmacist/Lab Tech/Patient), role profiles |
| `patients` | Patient records, MRN generation, emergency contacts |
| `appointments` | Doctor availability, booking with conflict detection, triage |
| `clinical` | Encounters, diagnoses, prescriptions, vitals |
| `inpatient` | **New.** Wards, beds, admissions, transfers, discharge summaries |
| `pharmacy` | Medicine catalog, batch/expiry tracking, dispensing with stock ledger |
| `laboratory` | Lab test catalog, orders, results with automatic abnormal-flagging |
| `billing` | Invoices, payments, insurance claims, Stripe Checkout + webhook |
| `notifications` | Email/SMS/in-app notifications with delivery status + retry |
| `ai_agent` | Multi-provider AI assistant (OpenAI/Anthropic/Groq) with risk classification, human-in-the-loop approval queue, per-user rate limiting, response caching |
| `analytics` | Operational dashboards (appointments, revenue, occupancy trends) |
| `core` | Shared abstract models, audit log viewer, permissions, PDF helpers |

## Security posture (see `settings_prod.py`)

HSTS, secure cookies, SSL redirect, `X-Frame-Options: DENY`, locked-down
CORS/CSRF trusted origins, structured file-based logging (including a
dedicated security log), and scoped DRF throttling on every AI endpoint
(default 30 req/min/user) and auth-scoped endpoints (10 req/min).

## Known intentional gaps / next steps

See the full audit for the complete list. Highest priority items not yet
implemented in this pass:

- Two-factor authentication for staff accounts
- OT/surgery scheduling, radiology (PACS/DICOM), blood bank modules
- Persisted (DB-backed) AI usage quota instead of the current cache-based
  soft limit, for hard multi-tenant billing enforcement
- CI pipeline (lint + test on push)
- Patient self-service portal (separate from staff-facing UI)
