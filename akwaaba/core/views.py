from datetime import date

from django.contrib.auth.decorators import login_required
from django.db.models import F
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from accounts.permissions import MODULES, levels_for

from . import metrics
from .crud import kpi


def healthz(request):
    """Liveness + database readiness (503 when the database is unreachable)."""
    from django.db import connection
    try:
        with connection.cursor() as c:
            c.execute("SELECT 1")
    except Exception:
        return HttpResponse("database unavailable", status=503, content_type="text/plain")
    return HttpResponse("ok")


@login_required
def dashboard(request):
    org = request.org
    if not org:
        return render(request, "core/no_org.html")
    lv = levels_for(request.user)
    has = lambda m: lv.get(m, 0) >= 1
    today, now = date.today(), timezone.now()
    k = metrics.hotel_kpis(org) if (has("rooms") or has("front_office") or has("billing")) else {}
    kpis, charts, ctx = [], {}, {}

    if has("rooms"):
        kpis.append(kpi("Occupancy today", k["occupancy"], "bi-building", "primary", suffix="%"))
    if has("billing"):
        kpis += [kpi("ADR", k["adr"], "bi-cash-coin", "success", prefix="GH₵"), kpi("RevPAR", k["revpar"], "bi-graph-up-arrow", "info", prefix="GH₵"),
                 kpi("Revenue (MTD)", round(metrics.revenue_total(org, now.replace(day=1, hour=0, minute=0, second=0))), "bi-wallet2", "warning", prefix="GH₵")]
        labels, vals = metrics.revenue_by_day(org)
        charts["revenue"] = {"labels": labels, "data": vals}
    if has("front_office"):
        from hospitality.models import Reservation
        kpis += [kpi("Arrivals today", k["arrivals"], "bi-box-arrow-in-right", "success"), kpi("Departures today", k["departures"], "bi-box-arrow-right", "danger")]
        ctx["arrivals"] = Reservation.objects.filter(organization=org, check_in=today, status__in=("confirmed", "pending")).select_related("guest", "room_type")[:6]
        s_l, s_v = metrics.source_mix(org)
        charts["sources"] = {"labels": s_l, "data": s_v}
    if has("rooms"):
        r_l, r_v = metrics.room_status_mix(org)
        charts["rooms"] = {"labels": r_l, "data": r_v}
    if has("housekeeping"):
        from housekeeping.models import HousekeepingTask
        kpis.append(kpi("Open housekeeping", HousekeepingTask.objects.filter(organization=org).exclude(status__in=("done", "verified")).count(), "bi-stars", "info"))
    if has("laundry"):
        from laundry.models import LaundryOrder
        kpis.append(kpi("Laundry in process", LaundryOrder.objects.filter(organization=org, status__in=("collected", "washing", "drying", "ironing")).count(), "bi-basket2", "primary"))
    if has("inventory"):
        from inventory.models import InventoryItem
        low = InventoryItem.objects.filter(organization=org, quantity__lte=F("reorder_level")).count()
        kpis.append(kpi("Low-stock items", low, "bi-box-seam", "danger" if low else "success"))
    if has("restaurant"):
        from restaurant.models import Order
        todays = Order.objects.filter(organization=org, created_at__date=today).exclude(status="cancelled")
        kpis += [kpi("Open kitchen orders", Order.objects.filter(organization=org, status__in=("open", "preparing")).count(), "bi-fire", "warning"),
                 kpi("F&B sales today", round(sum(float(o.total) for o in todays)), "bi-cup-hot", "success", prefix="GH₵")]
    if has("events"):
        from event.models import Event
        up = Event.objects.filter(organization=org, start__gte=now).exclude(status__in=("cancelled", "completed"))
        kpis.append(kpi("Upcoming events", up.count(), "bi-calendar-event", "primary"))
        ctx["events"] = up.filter(status__in=("confirmed", "proposal", "in_progress")).select_related("venue").order_by("start")[:5]
    if has("ai_revenue"):
        from ai_engine.forecasting import forecast_occupancy
        fc = forecast_occupancy(org, 14)
        charts["forecast"] = {"labels": [f["date"].strftime("%d %b") for f in fc], "otb": [f["otb"] for f in fc], "forecast": [f["forecast"] for f in fc],
                              "low": [f["low"] for f in fc], "high": [f["high"] for f in fc]}
    if has("ai_center"):
        from ai_engine.access import allowed_categories
        from ai_engine.models import AIInsight
        ctx["insights"] = AIInsight.objects.filter(organization=org, category__in=allowed_categories(request.user)).order_by("-created_at")[:6]

    access = [(label, lv[key]) for key, label, *_ in MODULES if lv.get(key, 0) > 0]
    ctx.update({"kpis": kpis[:8], "k": k, "charts": charts, "access": access, "has_charts": bool(charts)})
    return render(request, "core/dashboard.html", ctx)
