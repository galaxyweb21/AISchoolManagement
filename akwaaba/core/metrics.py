"""Shared KPI maths used by the dashboard, reports and the AI engine."""
from collections import Counter
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate
from django.utils import timezone

ACTIVE = ("confirmed", "checked_in", "checked_out")


def room_total(org):
    from hotels.models import Room
    return Room.objects.filter(organization=org).exclude(status="out_of_order").count()


def occupancy_series(org, start, end):
    from hospitality.models import Reservation
    total = room_total(org) or 1
    res = list(Reservation.objects.filter(organization=org, status__in=ACTIVE, check_in__lte=end, check_out__gt=start)
               .values_list("check_in", "check_out", "rate"))
    out, d = [], start
    while d <= end:
        n = sum(1 for ci, co, _ in res if ci <= d < co)
        rev = sum(float(r) for ci, co, r in res if ci <= d < co)
        out.append({"date": d, "occupied": n, "occ": min(100.0, round(n / total * 100, 1)), "revenue": rev})
        d += timedelta(days=1)
    return out, total


def hotel_kpis(org):
    from hospitality.models import Reservation
    today = date.today()
    day, total = occupancy_series(org, today, today)
    d = day[0]
    return {
        "rooms": total, "occupied": d["occupied"], "occupancy": d["occ"],
        "adr": round(d["revenue"] / d["occupied"], 2) if d["occupied"] else 0,
        "revpar": round(d["revenue"] / total, 2),
        "arrivals": Reservation.objects.filter(organization=org, check_in=today, status__in=("confirmed", "pending")).count(),
        "departures": Reservation.objects.filter(organization=org, check_out=today, status="checked_in").count(),
        "in_house": Reservation.objects.filter(organization=org, status="checked_in").count(),
    }


def revenue_by_day(org, days=14):
    from billing.models import Payment
    start = timezone.now() - timedelta(days=days - 1)
    rows = (Payment.objects.filter(organization=org, status="success", paid_at__gte=start.replace(hour=0, minute=0))
            .annotate(d=TruncDate("paid_at")).values("d").annotate(t=Sum("amount")))
    m = {r["d"]: float(r["t"]) for r in rows}
    labels = [(date.today() - timedelta(days=days - 1 - i)) for i in range(days)]
    return [d.strftime("%d %b") for d in labels], [m.get(d, 0) for d in labels]


def revenue_total(org, since=None):
    from billing.models import Payment
    qs = Payment.objects.filter(organization=org, status="success")
    if since:
        qs = qs.filter(paid_at__gte=since)
    return float(qs.aggregate(t=Sum("amount"))["t"] or 0)


def source_mix(org):
    from hospitality.models import Reservation
    c = Counter(Reservation.objects.filter(organization=org).values_list("source", flat=True))
    names = dict(Reservation.SOURCE)
    return [names.get(k, k) for k in c], list(c.values())


def room_status_mix(org):
    from hotels.models import Room
    rows = Room.objects.filter(organization=org).values("status").annotate(n=Count("id"))
    names = dict(Room.STATUS)
    return [names.get(r["status"], r["status"]) for r in rows], [r["n"] for r in rows]
