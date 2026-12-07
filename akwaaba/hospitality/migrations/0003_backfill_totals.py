"""Existing reservations get their stored nights / room total / tax / grand total (new reservations compute these on save)."""
from datetime import timedelta
from decimal import Decimal

from django.db import migrations


def backfill(apps, schema_editor):
    Reservation = apps.get_model("hospitality", "Reservation")
    q = Decimal("0.01")
    for r in Reservation.objects.select_related("organization").iterator():
        nights = max((r.check_out - r.check_in).days, 1)
        total = (Decimal(nights) * Decimal(r.rate or 0)).quantize(q)
        tax = ((total - Decimal(r.discount_amount or 0)) * Decimal(r.organization.tax_rate) / 100).quantize(q)
        Reservation.objects.filter(pk=r.pk).update(nights_count=nights, room_total=total, tax_amount=tax, grand_total=total - Decimal(r.discount_amount or 0) + tax)


class Migration(migrations.Migration):
    dependencies = [("hospitality", "0002_guest_language_reservation_checked_in_at_and_more")]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
