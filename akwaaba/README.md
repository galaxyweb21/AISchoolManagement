# Akwaaba AI – Event & Hotel Management

*Akwaaba* means **“welcome”** in Twi – the spirit of Ghanaian hospitality, powered by AI.

Multi-tenant Django 5 + Bootstrap 5 platform for hotels and event venues: front office, rooms, housekeeping, laundry,
restaurant POS, inventory, events, billing (Paystack + PDF invoices), reports, audit trail and an AI engine.

## Quick start (local)
```bash
python -m venv venv && source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_demo          # demo hotel, events, F&B, invoices + AI insights
python manage.py runserver          # http://localhost:8000  ·  login: admin / admin12345
python manage.py test               # smoke tests for every page and workflow
```
## Bookings, check-out & billing flow (v1.2)
* **Booking wizard** (*Guests → New guest* or *Reservations → New reservation*): Guest → Stay → Pricing & payment → Review. Room types and rooms are filtered live by dates, party size
  and availability; the price (nights × rate, discount, tax, total) comes from one server-side calculation and is **stored** on the reservation. **Event wizard** does the same for venues
  (capacity + availability, days × daily rate, AI cost estimate, optional AI checklist).
* **Payments** – offline: cash, MTN MoMo, Telecel Cash, AirtelTigo Money, POS card, bank transfer, cheque (mobile-money number + transaction ID recorded); online: **Paystack** (card / mobile money / bank, full or part payment).
* **In-house only**: orders, laundry, guest requests and payments can only be attached to *checked-in* guests (or open invoices), never to guests who already left.
* **Final bill**: restaurant and laundry charges are either added to the stay's final bill or paid on the spot. At **check-out** every service must be on the bill and the balance must be **zero** – the check-out page shows what is blocking.
* **Late check-out fees** (Finance → *Late Check-out Policy*): free grace period (default 30 min), then a tier decides the % of the nightly rate – default **+0:30 → 25 %, +2 h → 50 %, +4 h → 75 %, +6 h → 100 % (one extra night, the cap)** –
  with a minimum fee, a cap, optional VIP exemption, front-desk "approve later check-out until HH:MM" and manager "waive fee". The fee is posted on the folio automatically and frozen at check-out.
* **Discounts** (Finance → *Discounts*): percentage or fixed, start and expiry date, scope (rooms / events / restaurant / laundry / invoices / all), minimum spend or nights, usage limit, by code or automatic (the best one wins).

## Notifications & emails
* The 🔔 bell (and *Notifications* inbox) alerts admin, manager and front desk when a check-out is **due soon** (default 2 h before), **time reached**, and **overdue** (hourly), plus finance (unpaid balance) and housekeeping (room to clean).
  A morning summary lists today's departures. Alerts also arrive by email for staff who have an address (switch off per user / per organization).
* Guests are emailed their **booking confirmation (+ invoice PDF), check-in welcome, check-out reminder / late notice, final invoice and receipts**, in the guest's preferred language.
* Everything is queued in the **Email Outbox** (Administration). If there is no internet or SMTP server, sending **fails silently**, nothing breaks, and it is retried automatically (admins can press *Retry*).
* Alerts run whenever someone has the app open; for 24/7 use schedule `python manage.py run_scheduled` every 5–10 minutes (a Render cron job is in `render.yaml`).
* Configure SMTP with `EMAIL_HOST`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL` (see `.env.example`).

## Restaurant POS & orders board
* **New order** opens a shopping-style ordering screen: dishes as photo cards (or a compact list), category chips, search (`/` focuses it), sort,
  vegetarian filter, 🔥 popular badges, a live cart with +/− steppers (kept across refreshes), order type, table / room (room service auto-picks the in-house guest), notes.
* **Orders & POS** is a board of order cards (status colour, item thumbnails, total, quick actions) with a grid ⇄ list switch, status chips and instant search.
* Upload dish photos in **Menu** (uses Pillow); without a photo a coloured card with the dish emoji is shown. For uploads in production mount a persistent disk
  and set `MEDIA_ROOT`, or move media to S3/Cloudinary.

## Database setup (PostgreSQL or MySQL)
SQLite is only the zero-setup default. For real use, create an empty database and put the settings in `.env` (copy `.env.example`), then run `python manage.py migrate`.
Check what the app is using at any time with `python manage.py db_info`.

**PostgreSQL** (recommended; needs 12+)
```sql
CREATE USER akwaaba_user WITH PASSWORD 'change-me';
CREATE DATABASE akwaaba OWNER akwaaba_user ENCODING 'UTF8';
```
```ini
DB_ENGINE=postgres
DB_NAME=akwaaba
DB_USER=akwaaba_user
DB_PASSWORD=change-me
DB_HOST=localhost
DB_PORT=5432
```
**MySQL 8+ / MariaDB 10.5+**
```sql
CREATE DATABASE akwaaba CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'akwaaba_user'@'localhost' IDENTIFIED BY 'change-me';
GRANT ALL PRIVILEGES ON akwaaba.* TO 'akwaaba_user'@'localhost'; FLUSH PRIVILEGES;
```
```ini
DB_ENGINE=mysql
DB_NAME=akwaaba
DB_USER=akwaaba_user
DB_PASSWORD=change-me
DB_HOST=localhost
DB_PORT=3306
```
`pip install -r requirements.txt` already includes both drivers (`psycopg2-binary`, and the pure-Python `PyMySQL` – no compiler needed on Windows).
Then: `python manage.py migrate` → `python manage.py seed_demo` (optional demo data) → `python manage.py createsuperuser`.
`DATABASE_URL` (e.g. `postgres://user:pass@host:5432/db` or `mysql://…`) works too and takes priority – Render and Docker use it.
The app avoids database-specific column types (no JSON columns), so it also runs on SQLite builds without the JSON extension. The test-suite passes on SQLite and PostgreSQL.

## Updating an existing install
Replace the project files, then: `pip install -r requirements.txt` → `python manage.py migrate` → (`DEBUG=False` only) `python manage.py collectstatic --no-input` →
restart the server (Docker: `docker compose up --build`) → hard-refresh the browser (**Ctrl+F5**). The footer badge shows the running version
(`v1.2.0` or later) – if it is older, the old files are still being served.

## Languages (offline)
English · French · Arabic (full right-to-left layout) · Hausa · Twi · Ewe · Ga. Switch from the 🌐 menu (remembered per user and in a cookie; the browser language is used the first time).
Translations are plain local files (`core/i18n_catalog.py`) applied by the server – **no internet, API or JavaScript needed**, so everything also works on an offline/LAN install
(Bootstrap, icons, charts and fonts, including Arabic and Ewe/Twi letters, are bundled). Untranslated text simply stays in English.
* French, Arabic and Hausa cover the full UI chrome; **Twi and Ewe are partial drafts, Ga is a starter** – please have native speakers review them.
* **Administration → Languages** lets admins fix or add any translation (saved per organization, instant), see progress, export / import JSON for translators.
* `python manage.py i18n_scan [--write]` lists screen text that has no translation yet and registers it in the editor.
* Adding a language: add a column to `ORDER`/`ROWS` in `core/i18n_catalog.py` and a row to `LANGS` in `core/i18n.py`.

## Roles & access control
Seven roles, 17 permission modules, three levels per module: **none** (hidden) · **view** (read-only) · **manage** (create/edit/run actions).
Deleting records also needs the Administrator or General Manager role. Enforcement covers the sidebar, every list/form/action, the dashboard,
each report, the AI pages **and the AI chat/briefing (which only sees data the user's role can open)**.

| Module | Admin | Manager | Front desk | Housekeeping | Restaurant | Finance | Events |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Front office (reservations, guests, requests) | M | M | M | – | V | V | – |
| Rooms & property | M | M | V | V | V | – | – |
| Housekeeping & maintenance | M | M | M | M | – | – | – |
| Laundry | M | M | M | M | – | V | – |
| Events | M | M | V | – | V | V | M |
| Restaurant & POS | M | M | V | – | M | V | V |
| Inventory | M | M | – | M | M | V | – |
| Invoices & payments | M | M | M | – | – | M | – |
| Reports (+ each report's own module) | V | V | – | – | V | V | V |
| AI command center & chat | M | M | V | V | V | V | V |
| AI revenue / operations / guest / events | M | M | see matrix | | | | |
| Staff & roles · Organization · Audit | M | M/V/V | – | – | – | –/–/V | – |

*M = manage, V = view, – = none.* Administrators can edit this matrix per organization at **Administration → Roles & Permissions**
(changes apply instantly; "Reset to defaults" restores it). Safeguards: admins can't be locked out; only admins can create/edit administrators;
nobody can delete their own account; read-only modules (reports, audit) are capped at view. Demo logins (password `demo12345`):
`manager`, `frontdesk`, `hk0`, `chef`, `finance`, `events` — plus `admin / admin12345`.

## Front-end assets
Bootstrap 5.3, Bootstrap Icons, Chart.js and the Inter font are **vendored locally** in `static/vendor/` (no CDN calls; works offline and behind strict firewalls).
Served by WhiteNoise (the footer shows the release from `config/version.py`, also at `/version/`); run `collectstatic` for production (done by `build.sh` and the Dockerfile).

## Apps
| App | Purpose |
|---|---|
| `core` | CRUD engine (modal forms, auto-filter, CSV export), dashboard, KPIs |
| `accounts` / `organization` | Users & roles, tenants, departments, sign-up |
| `hotels` / `hospitality` | Properties, room types, rooms · guests, reservations, check-in/out, requests, feedback |
| `housekeeping` / `laundry` / `restaurant` / `inventory` | Operations modules |
| `event` | Venues, events, tasks, vendors, RSVPs |
| `billing` | Invoices, payments, PDF (xhtml2pdf), Paystack |
| `reports` / `audit` | Analytics with CSV/PDF export · immutable activity log |
| `ai_engine` | Forecasting, pricing, no-show risk, NLP, optimisation, planner, concierge |

## AI features (all built in, no API key needed)
Occupancy forecast with confidence bands · dynamic pricing with reasons · no-show probability · guest RFM/CLV ·
review sentiment + topics + reply drafts · housekeeping auto-dispatch · stock-out forecasting & reorder qty ·
menu engineering (Star/Plowhorse/Puzzle/Dog) · payment anomaly detection · event attendance, budget, staffing & risk ·
auto run-of-show checklists · executive briefing and chat concierge (upgrades to a Groq-hosted LLM when `GROQ_API_KEY` is set; `GROQ_MODEL` defaults to `llama-3.3-70b-versatile`).
Run `python manage.py run_ai_analysis` nightly (Render cron job included).

## Paystack
* **Demo (default):** with no keys the invoice "Pay online" button opens a simulated checkout so the full flow works.
* **Go live:** set `PAYSTACK_SECRET_KEY` (+ `PAYSTACK_PUBLIC_KEY`), `SITE_URL`, and add the webhook
  `https://<your-domain>/billing/paystack/webhook/` in the Paystack dashboard. Amounts are verified server-side
  (status, amount, currency) and webhooks are HMAC-SHA512 verified and idempotent.

## Docker
```bash
cp .env.example .env && docker compose up --build        # http://localhost:8000 (Postgres, demo data)
```
## GitHub
```bash
git init && git add . && git commit -m "Akwaaba" && git branch -M main
git remote add origin git@github.com:<you>/akwaaba.git && git push -u origin main
```
CI (`.github/workflows/ci.yml`) runs checks, migrations check, tests on Postgres, and a Docker build.

## Deploy to Render
1. Push to GitHub → Render **New + → Blueprint** → select the repo (uses `render.yaml`: web service, Postgres, nightly AI cron).
2. Set `SITE_URL`, and (for live payments) the Paystack keys. `SECRET_KEY` is generated; HTTPS, HSTS and secure cookies turn on when `DEBUG=False`.
3. Create the first admin: Render shell → `python manage.py createsuperuser`, or use `/accounts/register/` to onboard a hotel.

## Production checklist
Strong `SECRET_KEY` · `DEBUG=False` · Postgres · live Paystack keys + webhook · object storage for media if you add uploads ·
background scheduler for `run_ai_analysis` · backups · replace the hand-calibrated risk weights with models trained on your own data.
