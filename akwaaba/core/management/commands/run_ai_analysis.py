from django.core.management.base import BaseCommand

from ai_engine.insights import run_all
from organization.models import Organization


class Command(BaseCommand):
    help = "Run all AI models for every organization (schedule daily with cron / Render cron job)."

    def handle(self, *a, **k):
        for org in Organization.objects.filter(is_active=True):
            self.stdout.write(f"{org}: {run_all(org)} insights")
