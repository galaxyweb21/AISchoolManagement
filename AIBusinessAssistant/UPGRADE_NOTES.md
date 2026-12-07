# Enterprise refresh and maintenance notes

## What changed

- Added an offline-compatible Font Awesome class fallback at the path already referenced by the templates, so existing icon markup remains visible without an external font download.
- Refined shared page styling for cards, forms, tables, modals, dropdowns, focus states, and mobile layouts.
- Reworked the dashboard shell and AI Business Assistant panel with suggested prompts, accessible status/live regions, responsive chat layout, and server-backed conversation history.
- Scoped browser chat cache keys to the signed-in user and active business; added a tenant-scoped `DELETE` endpoint to clear saved chat history.
- Replaced unsafe dynamic HTML insertion for insights, alerts, risks, and stock names with text-safe DOM rendering.
- Made Groq client creation lazy so a missing API key does not break Django app startup; added input validation and safer API error handling.
- Corrected the dashboard insight redirect and changed logout controls to CSRF-protected POST forms.
- Updated the Django baseline to 5.2.19 LTS and Django REST framework to 3.18.3; migrated static storage configuration to `STORAGES`.
- Added a zero-configuration SQLite fallback for local development, optional MySQL configuration, production environment guards, and the Africa/Accra timezone.
- Updated the setup guide and `.env.example`.

## Validation performed

- Python syntax/AST validation: passed for all 92 Python source files.
- Dashboard inline JavaScript syntax validation with Node: passed.
- Template static-file reference scan: passed; no missing referenced static files.
- Icon fallback coverage scan: passed for all referenced `fa-*` icon classes.
- CSS delimiter sanity checks: passed for the updated stylesheets.
- Original ZIP integrity check: passed before edits; final ZIP integrity checked after packaging.

A full Django system check, migration check, database-backed test suite, and browser end-to-end test were **not run** in the build environment because Django and the project dependencies are not installed there. Install `requirements.txt`, configure `.env`, then run `python manage.py check`, `python manage.py migrate --check`, and `python manage.py test` before production deployment.

## Credentials

The original `.env` is intentionally not included in the refreshed ZIP. Copy `.env.example` to `.env`, insert a new private `SECRET_KEY`, and configure database and Groq credentials locally or in your deployment environment. No uploaded secrets are redistributed.
