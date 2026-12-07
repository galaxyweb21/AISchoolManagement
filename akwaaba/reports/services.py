from datetime import date, timedelta

from django.db.models import Count, Sum
from django.db.models.functions import TruncDate

from core.metrics import occupancy_series


def _r(title, columns, rows, labels, data, ctype="bar", label="Value", summary=None):
    return {"title": title, "columns": columns, "rows": rows, "chart": {"type": ctype, "labels": labels, "data": data, "label": label},
            "summary": summary or []}


def occupancy(org, start, end):
    s, total = occupancy_series(org, start, end)
    rows = [[x["date"].strftime("%d %b %Y"), x["occupied"], f"{x['occ']}%", f"{x['revenue']:,.2f}",
             f"{x['revenue'] / x['occupied']:,.2f}" if x["occupied"] else "—"] for x in s]
    avg = sum(x["occ"] for x in s) / len(s) if s else 0
    rev = sum(x["revenue"] for x in s)
    return _r("Occupancy & rooms revenue", ["Date", "Rooms sold", "Occupancy", "Room revenue (GH₵)", "ADR (GH₵)"], rows,
              [x["date"].strftime("%d %b") for x in s], [x["occ"] for x in s], "line", "Occupancy %",
              [("Avg occupancy", f"{avg:.1f}%"), ("Room revenue", f"GH₵{rev:,.0f}"), ("RevPAR", f"GH₵{rev / (total * max(len(s), 1)):,.2f}")])


def revenue(org, start, end):
    from billing.models import Payment
    qs = Payment.objects.filter(organization=org, status="success", paid_at__date__range=(start, end))
    by = qs.values("method").annotate(n=Count("id"), t=Sum("amount")).order_by("-t")
    names = dict(Payment.METHODS)
    rows = [[names.get(r["method"], r["method"]), r["n"], f"{r['t']:,.2f}"] for r in by]
    tot = sum(float(r["t"]) for r in by)
    return _r("Collections by payment method", ["Method", "Payments", "Amount (GH₵)"], rows, [r[0] for r in rows],
              [float(r["t"]) for r in by], "doughnut", "GH₵", [("Total collected", f"GH₵{tot:,.0f}"), ("Transactions", sum(r["n"] for r in by))])


def fnb(org, start, end):
    from restaurant.models import OrderItem
    qs = (OrderItem.objects.filter(organization=org, created_at__date__range=(start, end)).exclude(order__status="cancelled")
          .values("menu_item__name", "menu_item__cost").annotate(q=Sum("quantity"), rev=Sum("price")).order_by("-q"))
    rows, labels, data, rev_t = [], [], [], 0
    for r in qs:
        revenue_ = sum(float(i.amount) for i in OrderItem.objects.filter(organization=org, menu_item__name=r["menu_item__name"], created_at__date__range=(start, end)).exclude(order__status="cancelled"))
        rows.append([r["menu_item__name"], r["q"], f"{revenue_:,.2f}"])
        labels.append(r["menu_item__name"]); data.append(r["q"]); rev_t += revenue_
    return _r("Food & beverage sales", ["Item", "Qty sold", "Revenue (GH₵)"], rows, labels[:10], data[:10], "bar", "Qty",
              [("F&B revenue", f"GH₵{rev_t:,.0f}"), ("Items sold", sum(data))])


def housekeeping(org, start, end):
    from housekeeping.models import HousekeepingTask
    qs = HousekeepingTask.objects.filter(organization=org, created_at__date__range=(start, end))
    by = qs.values("assigned_to__username").annotate(n=Count("id"))
    rows = []
    for r in by:
        done = qs.filter(assigned_to__username=r["assigned_to__username"], status__in=("done", "verified")).count()
        rows.append([r["assigned_to__username"] or "Unassigned", r["n"], done, f"{done / r['n'] * 100:.0f}%"])
    return _r("Housekeeping performance", ["Attendant", "Tasks", "Completed", "Completion"], rows, [r[0] for r in rows], [r[2] for r in rows],
              "bar", "Completed", [("Tasks", qs.count()), ("Completed", qs.filter(status__in=("done", "verified")).count())])


def inventory(org, start, end):
    from inventory.models import InventoryItem
    agg = {}
    for i in InventoryItem.objects.filter(organization=org):
        a = agg.setdefault(i.get_category_display(), [0, 0.0])
        a[0] += 1
        a[1] += float(i.stock_value)
    rows = [[k, v[0], f"{v[1]:,.2f}"] for k, v in sorted(agg.items(), key=lambda x: -x[1][1])]
    return _r("Inventory valuation", ["Category", "SKUs", "Value (GH₵)"], rows, [r[0] for r in rows], [agg[r[0]][1] for r in rows],
              "doughnut", "GH₵", [("Total stock value", f"GH₵{sum(v[1] for v in agg.values()):,.0f}")])


def events(org, start, end):
    from event.models import Event
    qs = Event.objects.filter(organization=org, start__date__range=(start, end)).select_related("venue")
    rows = [[e.name, e.get_event_type_display(), e.start.strftime("%d %b %Y"), e.expected_guests, f"{e.budget:,.2f}", e.get_status_display()] for e in qs]
    by = qs.values("status").annotate(n=Count("id"))
    return _r("Event pipeline", ["Event", "Type", "Date", "Guests", "Budget (GH₵)", "Status"], rows, [b["status"].title() for b in by],
              [b["n"] for b in by], "doughnut", "Events", [("Events", qs.count()), ("Total budget", f"GH₵{sum(float(e.budget) for e in qs):,.0f}")])


REPORTS = {   # slug: (title, icon, builder, module the viewer also needs)
    "occupancy": ("Occupancy & Revenue", "bi-building", occupancy, "front_office"),
    "revenue": ("Collections", "bi-wallet2", revenue, "billing"),
    "fnb": ("Food & Beverage", "bi-cup-hot", fnb, "restaurant"),
    "housekeeping": ("Housekeeping", "bi-stars", housekeeping, "housekeeping"),
    "inventory": ("Inventory Valuation", "bi-box-seam", inventory, "inventory"),
    "events": ("Event Pipeline", "bi-calendar-event", events, "events"),
}
