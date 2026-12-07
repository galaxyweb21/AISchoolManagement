"""Who is *in house*: services, payments and requests attach to checked-in guests, never to people who have left."""
from django.db.models import Q


def inhouse_reservations(org):
    from .models import Reservation
    return Reservation.objects.filter(organization=org, status="checked_in")


def inhouse_guests(org):
    from .models import Guest
    return Guest.objects.filter(organization=org, reservations__status="checked_in").distinct()


def inhouse_rooms(org):
    from hotels.models import Room
    return Room.objects.filter(organization=org, reservation__status="checked_in").distinct()


def keep_current(qs, instance, field):
    """When editing an old record keep its current value selectable even if it is no longer in house."""
    cur = getattr(instance, f"{field}_id", None) if instance else None
    return qs.model.objects.filter(Q(pk__in=qs.values("pk")) | Q(pk=cur)) if cur else qs


def guest_choices(qs, org, instance):
    return keep_current(inhouse_guests(org), instance, "guest")


def room_choices(qs, org, instance):
    return keep_current(inhouse_rooms(org), instance, "room")


def reservation_choices(qs, org, instance):
    return keep_current(inhouse_reservations(org), instance, "reservation")


def open_invoice_choices(qs, org, instance):
    """Payments go to open invoices of in-house / upcoming guests (or non-stay invoices such as events) – not to checked-out stays."""
    from billing.models import Invoice
    base = Invoice.objects.filter(organization=org).exclude(status="void").filter(
        Q(reservation__isnull=True) | Q(reservation__status__in=("pending", "confirmed", "checked_in")))
    return keep_current(base, instance, "invoice")
