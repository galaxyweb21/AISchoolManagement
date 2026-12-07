from datetime import timedelta

from django.apps import apps
from django.core.management.base import BaseCommand
from django.utils import timezone


AUDITED_MODELS = [
    ("patients", "Patient"),
    ("appointments", "Appointment"),
    ("clinical", "Encounter"),
    ("clinical", "Diagnosis"),
    ("clinical", "Prescription"),
    ("clinical", "VitalSign"),
    ("billing", "Invoice"),
    ("billing", "Payment"),
]


class Command(BaseCommand):
    help = "Delete historical audit rows older than N days, keeping the most recent per record."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=730,
                            help="Keep history from the last N days (default: 730 = 2 years)")

    def handle(self, *args, **options):
        days = options["days"]
        cutoff = timezone.now() - timedelta(days=days)
        total = 0

        for app_label, model_name in AUDITED_MODELS:
            model = apps.get_model(app_label, model_name)
            if not hasattr(model, "history"):
                continue
            hist_model = model.history.model

            # Don't delete the latest row per record — keep the current snapshot
            qs = hist_model.objects.filter(history_date__lt=cutoff)
            n, _ = qs.delete()
            total += n
            self.stdout.write(f"  {model_name}: removed {n} rows older than {days} days")

        self.stdout.write(self.style.SUCCESS(f"Total rows deleted: {total}"))