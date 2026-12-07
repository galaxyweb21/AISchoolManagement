"""Event booking wizard: client & event → date & venue (auto-filtered) → budget & payment → review."""
import json
import math
from datetime import datetime, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import require
from ai_engine.planner import PROFILES, generate_checklist
from billing import services as bs
from billing.models import Payment
from core.crud import fail, ok
from core.i18n import tr_fmt

from .models import Event, Venue

BLOCKING = ("proposal", "confirmed", "in_progress")
Q2 = Decimal("0.01")


def _dt(v, label):
    try:
        d = datetime.fromisoformat(str(v))
    except ValueError:
        raise ValueError(f"Choose a valid {label} date and time.")
    return timezone.make_aware(d) if timezone.is_naive(d) else d


def venues_for(org, start, end, guests, exclude=None):
    busy = Event.objects.filter(organization=org, status__in=BLOCKING, start__lt=end, end__gt=start)
    if exclude:
        busy = busy.exclude(pk=exclude)
    taken = set(busy.values_list("venue_id", flat=True))
    days = max((end.date() - start.date()).days + 1, 1)
    out = []
    for v in Venue.objects.filter(organization=org, is_active=True).select_related("hotel").order_by("capacity"):
        out.append({"id": v.pk, "name": v.name, "hotel": v.hotel.name if v.hotel_id else "", "capacity": v.capacity, "features": v.features, "location": v.location,
                    "rate": float(v.daily_rate), "days": days, "total": float(Decimal(v.daily_rate) * days), "free": v.pk not in taken, "fits": v.capacity >= guests,
                    "fill": round(guests / v.capacity * 100) if v.capacity else 0})
    return out


def make_quote(org, venue, start, end, code="", guests=0, etype="other"):
    days = max((end.date() - start.date()).days + 1, 1)
    rate = Decimal(venue.daily_rate) if venue else Decimal(0)
    total = (rate * days).quantize(Q2)
    disc, msg = bs.find_discount(org, "event", total, 0, code)
    disc_amt = disc.amount_for(total) if disc else Decimal(0)
    tax = ((total - disc_amt) * Decimal(org.tax_rate) / 100).quantize(Q2)
    prof = PROFILES.get(etype, PROFILES["other"])
    attend = round(guests * prof["show"])
    return {"days": days, "rate": float(rate), "venue_total": float(total), "discount_name": disc.name if disc else "", "discount_label": disc.label if disc else "",
            "discount_amount": float(disc_amt), "discount_error": msg, "tax_rate": float(org.tax_rate), "tax": float(tax), "total": float(total - disc_amt + tax),
            "estimate": {"attendance": attend, "per_head": prof["per_head"], "cost": round(attend * prof["per_head"] * 1.12 + float(rate)), "staff": max(2, math.ceil(attend / prof["staff_ratio"]))}}, disc


@require("events", "manage")
def wizard(request):
    from billing.models import Payment
    now = timezone.localtime().replace(minute=0, second=0, microsecond=0)
    start = (now + timedelta(days=1)).replace(hour=9)
    return render(request, "event/wizard.html", {"types": Event.TYPES, "methods": Payment.METHODS, "start": start.strftime("%Y-%m-%dT%H:%M"), "end": (start.replace(hour=17)).strftime("%Y-%m-%dT%H:%M"),
                                                  "min": now.strftime("%Y-%m-%dT%H:%M"), "tax_rate": request.org.tax_rate})


@require("events", "manage")
def api_venues(request):
    g = request.GET
    try:
        start, end = _dt(g.get("start"), "start"), _dt(g.get("end"), "end")
        if end <= start:
            raise ValueError("The event must end after it starts.")
        guests = max(int(g.get("guests") or 1), 1)
    except (ValueError, TypeError) as exc:
        return JsonResponse({"ok": False, "message": str(exc)}, status=400)
    return JsonResponse({"ok": True, "venues": venues_for(request.org, start, end, guests, g.get("exclude"))})


@require("events", "manage")
def api_quote(request):
    g = request.GET
    try:
        start, end = _dt(g.get("start"), "start"), _dt(g.get("end"), "end")
        venue = Venue.objects.filter(organization=request.org, pk=g.get("venue")).first() if g.get("venue") else None
        guests = max(int(g.get("guests") or 1), 1)
    except (ValueError, TypeError) as exc:
        return JsonResponse({"ok": False, "message": str(exc)}, status=400)
    q, _ = make_quote(request.org, venue, start, end, g.get("code", ""), guests, g.get("type", "other"))
    return JsonResponse({"ok": True, **q})


@require("events", "manage")
@require_POST
def api_submit(request):
    org = request.org
    try:
        b = json.loads(request.body)
        c, e, p = b.get("client") or {}, b.get("event") or {}, b.get("pricing") or {}
        name, client = (e.get("name") or "").strip(), (c.get("name") or "").strip()
        if not client or not name:
            raise ValueError("Enter the client's name and the event name.")
        email = (c.get("email") or "").strip()
        if email:
            try:
                validate_email(email)
            except ValidationError:
                raise ValueError("Enter a valid email address.")
        start, end = _dt(e.get("start"), "start"), _dt(e.get("end"), "end")
        if end <= start:
            raise ValueError("The event must end after it starts.")
        guests = max(int(e.get("guests") or 1), 1)
        etype = e.get("type") if e.get("type") in dict(Event.TYPES) else "other"
        venue = Venue.objects.filter(organization=org, pk=e.get("venue"), is_active=True).first() if e.get("venue") else None
        if e.get("venue") and not venue:
            raise ValueError("Choose a venue.")
        if venue:
            if venue.capacity < guests:
                raise ValueError(f"{venue.name} holds at most {venue.capacity} guests.")
            if not next((v for v in venues_for(org, start, end, guests) if v["id"] == venue.pk), {"free": False})["free"]:
                raise ValueError(f"{venue.name} is already booked for those dates.")
        budget = Decimal(str(p.get("budget") or 0)).quantize(Q2)
        deposit = Decimal(str(p.get("deposit") or 0)).quantize(Q2)
        if budget < 0 or deposit < 0:
            raise ValueError("Amounts can't be negative.")
        method = p.get("pay_method") or "bank"
        if deposit > 0 and method not in dict(Payment.METHODS):
            raise ValueError("Choose a payment method.")
        if deposit > 0 and method.startswith("momo") and not (p.get("pay_phone") or "").strip():
            raise ValueError("Enter the mobile money number.")
        if deposit > 0:
            bs.check_reference(p.get("pay_ref"))
    except (ValueError, TypeError, ArithmeticError) as exc:
        return fail(str(exc) or "Please check the form.")
    except json.JSONDecodeError:
        return fail("Bad request")
    q, disc = make_quote(org, venue, start, end, p.get("discount_code", ""), guests, etype)
    if p.get("discount_code") and not disc:
        return fail(q["discount_error"] or "That discount code isn't valid.")
    if deposit > Decimal(str(q["total"])) and venue:
        return fail("The deposit can't be more than the venue total.")
    status = "confirmed" if e.get("status") == "confirmed" else "proposal"
    with transaction.atomic():
        ev = Event.objects.create(organization=org, name=name[:160], event_type=etype, venue=venue, client_name=client[:120], client_email=email, client_phone=(c.get("phone") or "")[:30],
                                  start=start, end=end, expected_guests=guests, budget=budget, deposit=deposit, status=status, notes=(p.get("notes") or "")[:1000], discount=disc)
        bs.redeem(disc)
        inv = bs.invoice_for_event(ev, record_deposit=False) if venue or deposit else None
        redirect_url = reverse("event:event_detail", args=[ev.pk])
        if inv and deposit > 0:
            if method == "paystack":
                try:
                    _, redirect_url = bs.start_online_payment(inv, deposit)
                except Exception as exc:
                    transaction.set_rollback(True)
                    return fail(str(exc) or "Could not start the online payment.", 502)
            else:
                bs.record_payment(inv, deposit, method, (p.get("pay_phone") or "").strip(), (p.get("pay_ref") or "").strip())
        if b.get("checklist", True):
            generate_checklist(ev)
    if b.get("send_email", True) and email:
        from notifications import mail
        mail.send_event(ev, inv)
    return ok(tr_fmt("Event {name} booked for {client}.", name=ev.name, client=client), redirect=redirect_url)
