"""Find UI strings that have no translation yet.

  python manage.py i18n_scan            # report per language
  python manage.py i18n_scan --write    # also add them to locale/django.pot and every language's .po (empty), ready to translate
Run it after `seed_demo` (it needs data to render pages as the demo admin).
"""
from django.core.management.base import BaseCommand
from django.test import Client
from django.urls import reverse

from core import i18n, locale_tools
from core.crud import REGISTRY


class Command(BaseCommand):
    help = "Report (and optionally register) UI strings missing from the translation catalog."

    def add_arguments(self, parser):
        parser.add_argument("--write", action="store_true")

    def handle(self, *a, **o):
        c = Client(HTTP_HOST="localhost")
        if not c.login(username="admin", password="admin12345"):
            self.stderr.write("Log in as the demo admin first (run seed_demo)."); return
        c.get("/")
        urls = ["/", "/ai/", "/ai/revenue/", "/ai/operations/", "/ai/sentiment/", "/ai/events/", "/reports/", "/accounts/roles/",
                "/accounts/password/", "/restaurant/pos/", "/languages/"]
        for cfg in REGISTRY:
            urls.append(reverse(f"{cfg.app}:{cfg.slug}_list"))
            if cfg.allow_create:
                urls.append(cfg.url("create"))
        found = set()
        for u in urls:
            r = c.get(u, HTTP_X_REQUESTED_WITH="XMLHttpRequest" if "/new/" in u else "")
            if r.status_code == 200:
                found |= i18n.extract_strings(r.content.decode())
        known = set(i18n.master_strings())
        missing = sorted(s for s in found if s not in known and len(s) < 120 and not any(ch.isdigit() for ch in s))
        self.stdout.write(f"{len(found)} strings on {len(urls)} pages; {len(missing)} not in the gettext catalog yet")
        for s in missing[:80]:
            self.stdout.write(f"  - {s}")
        if o["write"]:
            n = locale_tools.add_strings(missing)
            self.stdout.write(self.style.SUCCESS(f"Added {n} strings to locale/django.pot and every .po file – translate them, then run: python manage.py i18n_compile"))
