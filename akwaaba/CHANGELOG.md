# Changelog

## 1.2.2 – security & integrity hardening
- Security: the demo Paystack checkout is refused when `DEBUG=False` (startup error unless `PAYSTACK_SECRET_KEY` is set) and its route 404s when demo mode is off
- Security: `SECRET_KEY` must be 32+ chars in production; password minimum is now 12 (`PASSWORD_MIN_LENGTH`); session age 12 h; HSTS preload / referrer policy options
- Security: dashboard and AI chart data are embedded with `json_script` instead of `|safe`
- Security: audit-log IP only trusts `X-Forwarded-For` when `TRUST_X_FORWARDED_FOR=1` (uses the proxy-appended hop)
- Integrity: payments settle exactly once (row lock) – no duplicate receipts from callback + webhook; discount usage increments atomically and respects `max_uses`
- Integrity: booking re-checks availability inside a per-hotel lock, preventing double-booking
- Fix: the payment form no longer lists invoices of cancelled / checked-out reservations
- Ops: `/healthz/` now checks the database (503 if unreachable)
- Security: login lockout via django-axes (5 failures per username + IP, 15 min cool-off; `AXES_*` env vars), with tests
- CI: ruff, bandit, pip-audit, `check --deploy`, coverage, parallel tests, Trivy image scan, Dependabot; removed 38 unused imports
- Docker: multi-stage build (no compilers in the runtime image); `RUN_MIGRATIONS=0` to migrate as a separate release step
- Security: two-step verification (TOTP authenticator apps + 10 one-time backup codes) via django-otp. Enrolled users are always challenged; with `MFA_ENFORCE` (on by default when `DEBUG=False`) admin, manager and finance roles (`MFA_REQUIRED_ROLES`) must enrol at first sign-in. *Account security* page in the user menu; administrators can reset a colleague's second factor from Staff & Roles; setup, failures and resets are written to the audit trail
- Email: the outbox is now a proper queue – no more per-email threads. `EMAIL_DELIVERY=worker` (default when `DEBUG=False`) only stores mail; `python manage.py process_outbox --loop` sends it with row locking (SKIP LOCKED), a lease so workers never double-send, and exponential back-off (1 min → 6 h, 6 attempts). `inline` is used in development and tests. Render worker + docker-compose `worker` service added
- Media: `/media/` now requires sign-in and is tenant-scoped (`menu/org_<id>/…`, `avatars/org_<id>/…`), with `nosniff` and a sandboxed CSP; optional private S3 storage with expiring signed URLs (`requirements-s3.txt`, `AWS_STORAGE_BUCKET_NAME`). Files uploaded before this version stay where they are and remain available to signed-in users
- Receipts: every successful payment (cash, mobile money, POS, bank, Paystack) now gets a receipt number (`RCT-YYMM-00001`; existing payments are backfilled) and a redesigned PDF receipt – amount hero, paid-in-full / partial badge, what it was for, balance remaining, and a QR code that opens a public "genuine receipt" page (no customer details). The PDF is emailed automatically (one email per payment) and can be downloaded from Payments → Receipt
- Price lists (Front Office → Price Lists): room rates, event-venue rates and the restaurant menu as a print-ready page, a PDF, or an email to anyone who asks (attachment, audit-logged, visible in the Email Outbox). Always built from live prices; per-property filter; respects role permissions
- Seeding the demo no longer queues receipt emails
- Translations are now standard gettext catalogs (`locale/<lang>/LC_MESSAGES/django.po` + compiled `.mo`, template `locale/django.pot`) instead of Python dictionaries: editable in Poedit/Weblate, usable with `{% trans %}`/`gettext()` in new code, compiled with `python manage.py i18n_compile` (pure Python, no GNU gettext; `--check` runs in CI and `build.sh`). Per-organization overrides, the Languages screen and offline page translation are unchanged; export/import now also supports `.po`. Twi, Ewe and Ga remain drafts for native review
- Tenant isolation (defence in depth): while a signed-in user's request runs, every `TenantModel.objects` query is automatically limited to that user's organization (nothing for a user with no organization) and saving another organization's record is refused – so a view that forgets `organization=request.org` can no longer leak data. `Model.unscoped` / `organization.tenant.unscoped()` exist for the few cross-organization jobs (the polling scheduler uses it); commands, the mail worker and public pages are unaffected. New automated sweep: a second organization is denied every list, edit, delete and `<pk>` URL in the app
- Public price-list page (`/p/<organization-slug>/price-lists/`, off by default – tick *Public page where visitors request price lists by email* in Organization Profile): visitors choose room rates / venue rates / menu, leave name + email, and get the PDFs by email. Each request is kept as a lead (*Front Office → Price List Requests*, mark followed-up), staff get a notification, and it is audit-logged. Abuse protection: hidden honeypot, signed time-trap, and database-backed limits (2 per address per day, 5 per IP per hour, 100 per organization per day). Staff get the shareable link + QR code on the Price Lists screen
- Packaging: removed `.env`, `db.sqlite3`, uploaded media and `__pycache__` from the distribution

## 1.2.1
- Fix: `SQLite does not support JSONFields` on migrate – notification details no longer use a JSON column (works on any database)
- PostgreSQL / MySQL configuration via `DB_ENGINE` + `DB_*` variables or `DATABASE_URL`; `manage.py db_info` diagnostic

## 1.2.0
- Booking wizard (guest → stay → pricing & payment → review) with live availability, auto room-type/room filtering and stored nights × rate, discount, tax and totals
- Event wizard with venue filtering (capacity + availability), venue days × rate pricing, AI estimate and checklist
- Payments: cash, MTN / Telecel / AirtelTigo mobile money, POS card, bank, cheque (offline) or Paystack (online); partial online payments
- Services (payments, orders, laundry, requests) attach to checked-in guests only; restaurant & laundry can go on the final bill or be paid now; guests must settle everything before check-out
- Check-out page with late check-out fees (grace period + tiered % of the nightly rate, minimum, cap, VIP waiver, approved extensions)
- Notifications (bell + inbox) for check-out soon / due / overdue to admin, manager, front desk, finance and housekeeping; optional staff and guest emails
- Email outbox: booking, check-in, check-out, invoice and receipt emails (PDF attached) that fail silently offline and retry automatically
- Discounts with start / expiry dates, usage limits, conditions, automatic or code-based
- Pagination 20 / 25 per page; guest loyalty points optional
- Hundreds more translated strings (French, Arabic, Hausa; Twi/Ewe/Ga drafts) incl. emails and notifications

## 1.1.1
- Language translator: floating 🌐 button on every page (plus top bar, sidebar and login page)
- Footer pinned to the bottom of every page; version badge so you can confirm the update

## 1.1.0
- Restaurant: shopping-style POS ordering page (grid / list menu, categories, search, cart) and an orders board with grid / list views
- Multi-language UI: English, French, Arabic (RTL), Twi, Ewe, Ga (starter), Hausa – works fully offline; in-app translation editor
- Role-based access control with an admin-editable permission matrix
- Footer with version / build information and a `/version/` endpoint

## 1.0.0
- Initial release: hotel + events + F&B + billing (Paystack) + AI engine
