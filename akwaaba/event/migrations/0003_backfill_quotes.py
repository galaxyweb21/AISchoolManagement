"""Existing events get their stored venue days / rate / total / tax / quote."""
from decimal import Decimal

from django.db import migrations


def backfill(apps, schema_editor):
    Event = apps.get_model("event", "Event")
    q = Decimal("0.01")
    for e in Event.objects.select_related("organization", "venue").iterator():
        days = max((e.end.date() - e.start.date()).days + 1, 1)
        rate = Decimal(e.venue.daily_rate) if e.venue_id else Decimal(0)
        total = (rate * days).quantize(q)
        tax = ((total - Decimal(e.discount_amount or 0)) * Decimal(e.organization.tax_rate) / 100).quantize(q)
        Event.objects.filter(pk=e.pk).update(venue_days=days, venue_rate=rate, venue_total=total, tax_amount=tax, quote_total=total - Decimal(e.discount_amount or 0) + tax)


class Migration(migrations.Migration):
    dependencies = [("event", "0002_event_discount_event_discount_amount_and_more")]
    operations = [migrations.RunPython(backfill, migrations.RunPython.noop)]
