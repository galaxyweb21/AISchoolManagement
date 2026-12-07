"""Runs every AI model and stores the findings as actionable insights."""
from datetime import date, timedelta

from django.urls import reverse
from django.utils import timezone

from . import concierge, forecasting, operations
from .models import AIInsight


def run_all(org):
    from event.models import Event
    from hospitality.models import Feedback, Reservation
    from .planner import plan_event
    AIInsight.objects.filter(organization=org, is_read=True).delete()
    AIInsight.objects.filter(organization=org, is_read=False).delete()
    out = []

    def add(cat, sev, title, detail="", link=""):
        out.append(AIInsight(organization=org, category=cat, severity=sev, title=title, detail=detail, link=link))

    forecasting.score_reservations(org)
    fc = forecasting.forecast_occupancy(org, 14)
    if fc:
        peak = max(fc, key=lambda f: f["forecast"])
        low = min(fc, key=lambda f: f["forecast"])
        if peak["forecast"] >= 80:
            add("revenue", "success", f"High demand on {peak['date']:%a %d %b} (~{peak['forecast']}%)",
                "Raise rates and close discounted channels for this date.", reverse("ai_engine:revenue"))
        if low["forecast"] < 40:
            add("revenue", "warning", f"Demand dip on {low['date']:%a %d %b} (~{low['forecast']}%)",
                "Launch a flash offer or push a corporate/event package.", reverse("ai_engine:revenue"))
    risky = Reservation.objects.filter(organization=org, status__in=("pending", "confirmed"), check_in__gte=date.today(),
                                       check_in__lte=date.today() + timedelta(days=7), ai_noshow_risk__gte=0.6)
    if risky.exists():
        add("revenue", "warning", f"{risky.count()} reservation(s) at high no-show risk this week",
            "Request a deposit or send a confirmation message.", reverse("ai_engine:revenue"))
    for r in operations.inventory_insights(org):
        if r["level"] == "critical":
            add("inventory", "critical", f"Reorder {r['item'].name}",
                f"Stock {r['item'].quantity} {r['item'].unit}; suggested order {r['reorder_qty']}.", reverse("ai_engine:operations"))
    plan = operations.housekeeping_plan(org)
    if plan["total_minutes"] > 480:
        add("operations", "warning", f"Housekeeping backlog: {plan['total_minutes']//60}h {plan['total_minutes']%60}m of work",
            "Apply the AI dispatch plan or add staff.", reverse("ai_engine:operations"))
    neg = Feedback.objects.filter(organization=org, sentiment_label="negative", created_at__gte=timezone.now() - timedelta(days=30))
    if neg.count():
        add("guest", "warning", f"{neg.count()} negative review(s) in 30 days", "Respond within 24h with a service-recovery offer.", reverse("ai_engine:sentiment"))
    for ev in Event.objects.filter(organization=org, start__gte=timezone.now(), status__in=("confirmed", "proposal")).select_related("venue")[:10]:
        p = plan_event(ev)
        if p["risk"] >= 40:
            add("events", "warning" if p["risk"] < 55 else "critical", f"Event risk {p['risk']}/100: {ev.name}", p["flags"][0],
                reverse("event:event_detail", args=[ev.pk]))
    for a in operations.anomalies(org)[:6]:
        add("risk", a["severity"], a["title"], a["detail"])
    for seg in [s for s in operations.guest_segments(org) if s["segment"] == "At risk"][:2]:
        add("guest", "info", f"Win-back: {seg['guest']}", f"{seg['frequency']} stays but away {seg['recency']} days – send an offer.")
    AIInsight.objects.bulk_create(out)
    return len(out)
