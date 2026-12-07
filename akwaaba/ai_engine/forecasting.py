"""Demand forecasting, dynamic pricing and no-show prediction (pure-Python, no external ML deps)."""
import math
import statistics
from datetime import date, timedelta
from decimal import Decimal

from core.metrics import occupancy_series


def _linreg(ys):
    n = len(ys)
    if n < 2:
        return 0.0, (ys[0] if ys else 0.0)
    mx, my = (n - 1) / 2, sum(ys) / n
    den = sum((x - mx) ** 2 for x in range(n)) or 1
    slope = sum((x - mx) * (y - my) for x, y in enumerate(ys)) / den
    return slope, my - slope * mx


def forecast_occupancy(org, horizon=30, history=90):
    """Trend (linear regression) x day-of-week seasonality, blended with rooms already on the books.
    Returns [{date, otb, forecast, low, high}] where low/high is an ~80% band."""
    today = date.today()
    hist, _ = occupancy_series(org, today - timedelta(days=history), today - timedelta(days=1))
    future, _ = occupancy_series(org, today, today + timedelta(days=horizon - 1))
    ys = [h["occ"] for h in hist]
    slope, intercept = _linreg(ys)
    mean = statistics.fmean(ys) if ys else 0
    by_dow = {i: [h["occ"] for h in hist if h["date"].weekday() == i] for i in range(7)}
    idx = {i: (statistics.fmean(v) / mean if v and mean else 1.0) for i, v in by_dow.items()}
    sigma = statistics.pstdev(ys) if len(ys) > 1 else 8.0
    out = []
    for i, f in enumerate(future):
        trend = intercept + slope * (len(ys) + i)
        base = max(0.0, min(100.0, trend * idx[f["date"].weekday()]))
        w = 1 - 0.7 * i / max(horizon, 1)            # confidence in bookings-on-the-books fades with lead time
        pred = max(f["occ"], w * f["occ"] + (1 - w) * base)
        band = 1.28 * sigma * (0.4 + 0.6 * i / max(horizon, 1))
        out.append({"date": f["date"], "otb": f["occ"], "forecast": round(pred, 1),
                    "low": round(max(pred - band, f["occ"]), 1), "high": round(min(pred + band, 100), 1)})
    return out


def pricing_recommendations(org, room_type, days=14):
    """Dynamic pricing: forecast demand + weekday + local events + last-minute logic -> suggested rate."""
    from event.models import Event
    fc = forecast_occupancy(org, days)
    today = date.today()
    events = list(Event.objects.filter(organization=org, status__in=("confirmed", "in_progress", "proposal"),
                                       start__date__lte=today + timedelta(days=days), end__date__gte=today))
    base = Decimal(room_type.base_rate)
    rows = []
    for i, f in enumerate(fc):
        d, occ, reasons, mult = f["date"], f["forecast"], [], 1.0
        if occ >= 90: mult += .30; reasons.append("Very high demand")
        elif occ >= 75: mult += .18; reasons.append("High demand")
        elif occ >= 60: mult += .08; reasons.append("Healthy demand")
        elif occ < 35: mult -= .15; reasons.append("Soft demand – stimulate bookings")
        elif occ < 45: mult -= .08; reasons.append("Below-average demand")
        if d.weekday() in (4, 5): mult += .07; reasons.append("Weekend premium")
        hit = [e.name for e in events if e.start.date() <= d <= e.end.date()]
        if hit: mult += .10; reasons.append(f"Event in house: {hit[0]}")
        if i <= 3 and occ < 50: mult -= .05; reasons.append("Last-minute fill")
        mult = max(0.7, min(1.5, mult))
        rec = (base * Decimal(str(round(mult, 3)))).quantize(Decimal("1"))
        rows.append({"date": d, "occupancy": occ, "base": base, "recommended": rec,
                     "change_pct": round((mult - 1) * 100), "reasons": ", ".join(reasons) or "Stable demand"})
    return rows


SOURCE_RISK = {"direct": -0.3, "phone": 0.0, "walk_in": -0.8, "corporate": -0.4, "ota": 0.45, "event": -0.5}


def noshow_risk(res):
    """Logistic risk model (hand-calibrated weights) -> probability 0..1."""
    from hospitality.models import Reservation
    s = -1.4 + SOURCE_RISK.get(res.source, 0)
    lead = max((res.check_in - res.created_at.date()).days, 0) if res.created_at else 14
    s += min(lead, 120) / 60
    if res.deposit and res.total and res.deposit / res.total >= Decimal("0.2"):
        s -= 1.0
    past = Reservation.objects.filter(organization=res.organization, guest=res.guest).exclude(pk=res.pk)
    bad = past.filter(status__in=("cancelled", "no_show")).count()
    good = past.filter(status="checked_out").count()
    s += min(bad, 2) * 0.8 - min(good, 3) * 0.3
    if res.guest.vip:
        s -= 0.6
    return round(1 / (1 + math.exp(-s)), 3)


def score_reservations(org):
    from hospitality.models import Reservation
    qs = Reservation.objects.filter(organization=org, status__in=("pending", "confirmed"),
                                    check_in__gte=date.today()).select_related("guest")
    n = 0
    for r in qs:
        Reservation.objects.filter(pk=r.pk).update(ai_noshow_risk=noshow_risk(r))
        n += 1
    return n
