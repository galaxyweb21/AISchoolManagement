from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Count, Sum, Q, F, Avg
from django.db.models.functions import TruncDate, TruncMonth, ExtractHour, ExtractWeekDay
from django.utils import timezone


# ============================================================
# DATE RANGE HELPERS
# ============================================================

def default_range(days=30):
    """Return (start, end) for the last N days, inclusive of today."""
    end = timezone.localdate()
    start = end - timedelta(days=days - 1)
    return start, end


# ============================================================
# APPOINTMENTS
# ============================================================

def appointments_per_day(start=None, end=None):
    """[{date, count}] for the last N days."""
    from appointments.models import Appointment
    if not start:
        start, end = default_range(30)

    qs = (
        Appointment.objects
        .filter(scheduled_at__date__gte=start, scheduled_at__date__lte=end)
        .annotate(day=TruncDate("scheduled_at"))
        .values("day")
        .annotate(count=Count("id"))
        .order_by("day")
    )

    # Fill gaps with zeros
    by_date = {row["day"]: row["count"] for row in qs}
    out = []
    cur = start
    while cur <= end:
        out.append({"date": cur.isoformat(), "count": by_date.get(cur, 0)})
        cur += timedelta(days=1)
    return out


def appointments_by_status(start=None, end=None):
    from appointments.models import Appointment
    if not start:
        start, end = default_range(30)

    qs = (
        Appointment.objects
        .filter(scheduled_at__date__gte=start, scheduled_at__date__lte=end)
        .values("status")
        .annotate(count=Count("id"))
        .order_by("-count")
    )
    return list(qs)


def appointments_by_hour():
    """Distribution across hours of the day — all-time."""
    from appointments.models import Appointment
    return list(
        Appointment.objects
        .annotate(hour=ExtractHour("scheduled_at"))
        .values("hour")
        .annotate(count=Count("id"))
        .order_by("hour")
    )


def appointments_by_weekday():
    """Distribution across weekdays (1=Sunday..7=Saturday in Django)."""
    from appointments.models import Appointment
    rows = (
        Appointment.objects
        .annotate(dow=ExtractWeekDay("scheduled_at"))
        .values("dow")
        .annotate(count=Count("id"))
        .order_by("dow")
    )
    labels = {1: "Sun", 2: "Mon", 3: "Tue", 4: "Wed", 5: "Thu", 6: "Fri", 7: "Sat"}
    return [
        {"weekday": labels.get(r["dow"], "?"), "count": r["count"]}
        for r in rows
    ]


# ============================================================
# REVENUE / BILLING
# ============================================================

def revenue_per_day(start=None, end=None):
    from billing.models import Payment
    if not start:
        start, end = default_range(30)

    qs = (
        Payment.objects
        .filter(created_at__date__gte=start, created_at__date__lte=end)
        .annotate(day=TruncDate("created_at"))
        .values("day")
        .annotate(total=Sum("amount"))
        .order_by("day")
    )

    by_date = {row["day"]: float(row["total"] or 0) for row in qs}
    out = []
    cur = start
    while cur <= end:
        out.append({"date": cur.isoformat(), "total": by_date.get(cur, 0.0)})
        cur += timedelta(days=1)
    return out


def revenue_per_month(months=12):
    from billing.models import Payment
    start = (timezone.localdate().replace(day=1) - timedelta(days=30 * (months - 1)))
    return list(
        Payment.objects
        .filter(created_at__date__gte=start)
        .annotate(month=TruncMonth("created_at"))
        .values("month")
        .annotate(total=Sum("amount"))
        .order_by("month")
    )


def revenue_by_method(start=None, end=None):
    from billing.models import Payment
    if not start:
        start, end = default_range(30)
    return list(
        Payment.objects
        .filter(created_at__date__gte=start, created_at__date__lte=end)
        .values("method")
        .annotate(total=Sum("amount"), count=Count("id"))
        .order_by("-total")
    )


def outstanding_balance():
    """Sum of all unpaid invoice balances."""
    from billing.models import Invoice
    qs = Invoice.objects.exclude(status="PAID")
    total = Decimal("0.00")
    for inv in qs.only("total_amount", "amount_paid"):
        total += (inv.total_amount - inv.amount_paid)
    return float(total)


# ============================================================
# PATIENTS
# ============================================================

def patients_by_gender():
    from patients.models import Patient
    return list(
        Patient.objects
        .filter(is_active=True)
        .values("gender")
        .annotate(count=Count("id"))
        .order_by("-count")
    )


def patients_by_age_group():
    """Group active patients into 0–17, 18–34, 35–54, 55–74, 75+."""
    from patients.models import Patient
    from datetime import date

    today = date.today()
    buckets = {"0-17": 0, "18-34": 0, "35-54": 0, "55-74": 0, "75+": 0}
    for p in Patient.objects.filter(is_active=True).only("date_of_birth"):
        if not p.date_of_birth:
            continue
        age = today.year - p.date_of_birth.year - (
            (today.month, today.day) < (p.date_of_birth.month, p.date_of_birth.day)
        )
        if age < 18:
            buckets["0-17"] += 1
        elif age < 35:
            buckets["18-34"] += 1
        elif age < 55:
            buckets["35-54"] += 1
        elif age < 75:
            buckets["55-74"] += 1
        else:
            buckets["75+"] += 1
    return [{"group": k, "count": v} for k, v in buckets.items()]


def new_patients_per_week(weeks=12):
    from patients.models import Patient
    start = timezone.localdate() - timedelta(weeks=weeks)
    return list(
        Patient.objects
        .filter(created_at__date__gte=start)
        .annotate(week=TruncDate("created_at"))
        .values("week")
        .annotate(count=Count("id"))
        .order_by("week")
    )


# ============================================================
# DOCTOR PRODUCTIVITY
# ============================================================

def doctor_productivity(start=None, end=None, limit=10):
    """
    [{doctor, appointments, encounters, revenue}] for the period.
    """
    from appointments.models import Appointment
    from clinical.models import Encounter
    from billing.models import Invoice

    if not start:
        start, end = default_range(30)

    appts = (
        Appointment.objects
        .filter(scheduled_at__date__gte=start, scheduled_at__date__lte=end)
        .values("doctor__user__first_name", "doctor__user__last_name", "doctor_id")
        .annotate(appointments=Count("id"))
        .order_by("-appointments")[:limit]
    )
    rows = []
    for a in appts:
        doctor_id = a["doctor_id"]
        encounters = Encounter.objects.filter(
            doctor_id=doctor_id,
            started_at__date__gte=start, started_at__date__lte=end,
        ).count()
        revenue = Invoice.objects.filter(
            encounter__doctor_id=doctor_id,
            created_at__date__gte=start, created_at__date__lte=end,
        ).aggregate(total=Sum("total_amount"))["total"] or 0
        rows.append({
            "doctor": f"Dr. {a['doctor__user__first_name']} {a['doctor__user__last_name']}",
            "appointments": a["appointments"],
            "encounters": encounters,
            "revenue": float(revenue),
        })
    return rows


# ============================================================
# LAB / PHARMACY
# ============================================================

def lab_orders_by_status():
    from laboratory.models import LabOrder
    return list(
        LabOrder.objects.values("status").annotate(count=Count("id")).order_by("-count")
    )


def low_stock_count(threshold=20):
    from pharmacy.models import MedicineBatch
    return MedicineBatch.objects.filter(quantity__lt=threshold).count()


def expiring_soon_count(days=90):
    from pharmacy.models import MedicineBatch
    horizon = timezone.localdate() + timedelta(days=days)
    return MedicineBatch.objects.filter(expiry_date__lte=horizon).count()


# ============================================================
# AI
# ============================================================

def ai_usage_summary(start=None, end=None):
    from ai_agent.models import AgentLog
    if not start:
        start, end = default_range(30)
    qs = AgentLog.objects.filter(created_at__date__gte=start, created_at__date__lte=end)
    return {
        "total_calls": qs.count(),
        "total_tokens": qs.aggregate(t=Sum("tokens_used"))["t"] or 0,
        "pending_approvals": qs.filter(requires_approval=True, approved=False).count(),
        "by_agent": list(
            qs.values("agent_name").annotate(count=Count("id")).order_by("-count")[:8]
        ),
    }