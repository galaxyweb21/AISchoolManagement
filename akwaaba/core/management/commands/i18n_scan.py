"""Find UI strings that have no translation yet.

  python manage.py i18n_scan            # report per language
  python manage.py i18n_scan --write    # also add them to core/i18n_extra.json so they appear in Administration → Languages
Run it after `seed_demo` (it needs data to render pages as the demo admin).
"""
import json

from django.core.management.base import BaseCommand
from django.test import Client
from django.urls import reverse

from core import i18n
from core.crud import REGISTRY
from core.i18n_catalog import CATALOG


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
        known = set(CATALOG)
        missing = sorted(s for s in found if s not in known and len(s) < 120 and not any(ch.isdigit() for ch in s))
        self.stdout.write(f"{len(found)} strings on {len(urls)} pages; {len(missing)} not in the catalog yet")
        for s in missing[:80]:
            self.stdout.write(f"  - {s}")
        if o["write"]:
            i18n.EXTRA_PATH.write_text(json.dumps(sorted(set(missing) | set(json.loads(i18n.EXTRA_PATH.read_text()) if i18n.EXTRA_PATH.exists() else [])), ensure_ascii=False, indent=1), encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Wrote {i18n.EXTRA_PATH.name}"))
