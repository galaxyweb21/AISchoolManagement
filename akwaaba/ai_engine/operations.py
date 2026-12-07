"""Operational optimisation: housekeeping dispatch, inventory replenishment, menu engineering,
anomaly detection and guest segmentation."""
import math
import statistics
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal

from django.db.models import Sum
from django.utils import timezone

TASK_MINUTES = {"checkout_clean": 40, "daily": 25, "deep_clean": 90, "turndown": 15, "inspection": 10}
TASK_BASE = {"checkout_clean": 50, "daily": 25, "deep_clean": 20, "turndown": 15, "inspection": 10}
PRIORITY_BONUS = {"urgent": 40, "high": 20, "normal": 0, "low": -5}


def housekeeping_plan(org, apply=False):
    """Score tasks (checkout pressure, same-day arrivals, VIPs, overdue) then balance workload across staff."""
    from accounts.models import User
    from hospitality.models import Reservation
    from housekeeping.models import HousekeepingTask
    today, now = date.today(), timezone.now()
    arriving = {r.room_id: r for r in Reservation.objects.filter(organization=org, check_in=today, room__isnull=False)
                .select_related("guest")}
    arriving_types = defaultdict(int)
    for r in Reservation.objects.filter(organization=org, check_in=today, status__in=("confirmed", "pending")):
        arriving_types[r.room_type_id] += 1
    tasks = list(HousekeepingTask.objects.filter(organization=org, status__in=("pending", "in_progress"))
                 .select_related("room", "assigned_to"))
    scored = []
    for t in tasks:
        s, why = TASK_BASE.get(t.task_type, 20) + PRIORITY_BONUS.get(t.priority, 0), []
        if t.room_id in arriving:
            s += 30; why.append("guest arriving today")
            if arriving[t.room_id].guest.vip:
                s += 15; why.append("VIP arrival")
        elif arriving_types.get(t.room.room_type_id) and t.task_type == "checkout_clean":
            s += 12; why.append("room type in demand today")
        if t.due_at and t.due_at < now:
            s += 15; why.append("overdue")
        scored.append({"task": t, "score": round(s, 1), "why": ", ".join(why) or "routine",
                       "minutes": TASK_MINUTES.get(t.task_type, 25)})
    scored.sort(key=lambda x: -x["score"])
    staff = list(User.objects.filter(organization=org, role="housekeeping", is_active=True))
    load = {u.pk: 0 for u in staff}
    for row in scored:
        if staff:
            u = min(staff, key=lambda x: load[x.pk])
            load[u.pk] += row["minutes"]
            row["assignee"] = u
        else:
            row["assignee"] = row["task"].assigned_to
        if apply:
            t = row["task"]
            t.ai_priority_score = row["score"]
            if row["assignee"]:
                t.assigned_to = row["assignee"]
            t.save(update_fields=["ai_priority_score", "assigned_to", "updated_at"])
    workload = [{"user": u, "minutes": load[u.pk]} for u in staff]
    return {"rows": scored, "workload": workload, "total_minutes": sum(r["minutes"] for r in scored)}


def inventory_insights(org, window=30, safety_days=5):
    from inventory.models import InventoryItem, StockMovement
    since = timezone.now() - timedelta(days=window)
    used = {r["item"]: float(r["q"]) for r in StockMovement.objects.filter(
        organization=org, movement_type="out", created_at__gte=since).values("item").annotate(q=Sum("quantity"))}
    rows = []
    for it in InventoryItem.objects.filter(organization=org).select_related("supplier"):
        rate = used.get(it.pk, 0) / window
        qty = float(it.quantity)
        cover = qty / rate if rate else None
        lead = it.supplier.lead_time_days if it.supplier else 7
        target = rate * (lead + safety_days + 14)
        reorder = max(0, math.ceil(target - qty))
        level = "critical" if qty <= float(it.reorder_level) or (cover is not None and cover < lead) else \
            "watch" if cover is not None and cover < lead + safety_days + 7 else "ok"
        rows.append({"item": it, "daily_use": round(rate, 2), "cover_days": round(cover, 1) if cover is not None else None,
                     "reorder_qty": reorder if level != "ok" else 0, "level": level,
                     "cost": Decimal(reorder) * it.unit_cost if level != "ok" else Decimal(0)})
    order = {"critical": 0, "watch": 1, "ok": 2}
    rows.sort(key=lambda r: (order[r["level"]], r["cover_days"] if r["cover_days"] is not None else 9999))
    return rows


def menu_engineering(org, days=30):
    """Kasavana-Smith matrix: popularity x contribution margin -> Star / Plowhorse / Puzzle / Dog."""
    from restaurant.models import MenuItem, OrderItem
    since = timezone.now() - timedelta(days=days)
    sold = {r["menu_item"]: r["q"] for r in OrderItem.objects.filter(organization=org, created_at__gte=since)
            .exclude(order__status="cancelled").values("menu_item").annotate(q=Sum("quantity"))}
    items = list(MenuItem.objects.filter(organization=org))
    if not items:
        return []
    total = sum(sold.values()) or 1
    pop_cut = 0.7 * (1 / len(items))
    margins = [float(i.margin) for i in items]
    mg_cut = sum(float(i.margin) * sold.get(i.pk, 0) for i in items) / total if sold else statistics.fmean(margins)
    advice = {"Star": "Protect & promote – feature on the menu and train staff to upsell.",
              "Plowhorse": "Popular but low margin – re-cost, trim portion or nudge price up.",
              "Puzzle": "High margin, low demand – reposition, rename or have servers recommend it.",
              "Dog": "Low demand and low margin – consider removing."}
    out = []
    for i in items:
        q = sold.get(i.pk, 0)
        hi_pop, hi_mg = q / total >= pop_cut, float(i.margin) >= mg_cut
        cls = "Star" if hi_pop and hi_mg else "Plowhorse" if hi_pop else "Puzzle" if hi_mg else "Dog"
        out.append({"item": i, "sold": q, "margin": i.margin, "class": cls, "advice": advice[cls],
                    "revenue": i.price * q})
    return sorted(out, key=lambda r: -r["sold"])


def anomalies(org):
    """Statistical sweeps: payment outliers (z-score), duplicate payments, rate deviations, stock spikes."""
    from billing.models import Invoice, Payment
    from hospitality.models import Reservation
    found = []
    pays = list(Payment.objects.filter(organization=org, status="success").select_related("invoice"))
    if len(pays) >= 8:
        vals = [float(p.amount) for p in pays]
        mu, sd = statistics.fmean(vals), statistics.pstdev(vals) or 1
        for p in pays:
            z = (float(p.amount) - mu) / sd
            if abs(z) > 2.8:
                found.append({"severity": "warning", "title": f"Unusual payment {p.reference}",
                              "detail": f"GH₵{p.amount:,.2f} is {z:+.1f}σ from the average payment (GH₵{mu:,.0f})."})
    seen = {}
    for p in sorted(pays, key=lambda x: x.created_at):
        k = (p.invoice_id, p.amount)
        if k in seen and (p.created_at - seen[k]).total_seconds() < 900:
            found.append({"severity": "critical", "title": f"Possible duplicate payment on {p.invoice.number}",
                          "detail": f"Two payments of GH₵{p.amount:,.2f} within 15 minutes."})
        seen[k] = p.created_at
    for r in Reservation.objects.filter(organization=org, status__in=("confirmed", "checked_in")).select_related("room_type")[:500]:
        base = float(r.room_type.base_rate)
        if base and abs(float(r.rate) - base) / base > 0.45:
            found.append({"severity": "info", "title": f"Rate deviation on {r.code}",
                          "detail": f"Booked at GH₵{r.rate:,.0f} vs rack rate GH₵{base:,.0f} ({(float(r.rate)/base-1)*100:+.0f}%)."})
    for inv in Invoice.objects.filter(organization=org, status="overdue"):
        if inv.balance > 0:
            found.append({"severity": "warning", "title": f"Overdue invoice {inv.number}",
                          "detail": f"GH₵{inv.balance:,.2f} outstanding from {inv.customer_name}."})
    return found[:25]


def guest_segments(org):
    """RFM segmentation + simple customer-lifetime-value estimate."""
    from hospitality.models import Guest, Reservation
    today, rows = date.today(), []
    for g in Guest.objects.filter(organization=org):
        stays = list(Reservation.objects.filter(guest=g, status__in=("checked_out", "checked_in")))
        if not stays:
            continue
        last = max(s.check_out for s in stays)
        rec, freq = (today - last).days, len(stays)
        mon = sum(float(s.total) for s in stays)
        seg = ("Champion" if freq >= 3 and rec <= 120 else "Loyal" if freq >= 2 and rec <= 240 else
               "At risk" if freq >= 2 else "New" if rec <= 90 else "Dormant")
        clv = round(mon / freq * (freq + (2 if seg in ("Champion", "Loyal") else 0.5)), 0)
        rows.append({"guest": g, "recency": rec, "frequency": freq, "monetary": round(mon), "segment": seg, "clv": clv})
    return sorted(rows, key=lambda r: -r["clv"])
