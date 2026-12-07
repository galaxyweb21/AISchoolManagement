"""Check-out alerts + email retries. Schedule every 5–10 minutes (cron / Render cron job):  python manage.py run_scheduled"""
from django.core.management.base import BaseCommand

from notifications import mail, services


class Command(BaseCommand):
    help = "Run the check-out watcher and retry any emails that could not be sent."

    def handle(self, *a, **k):
        n = services.run_due_checks()
        r = mail.retry_failed(limit=50)
        self.stdout.write(f"{n} notifications created, {r} queued emails delivered")
