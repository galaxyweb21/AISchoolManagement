"""Multi-step booking wizard (guest → stay → pricing & payment → review), availability, pricing, check-in and check-out."""
import json
from collections import Counter
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import can, require
from billing import services as bs
from billing.models import Payment
from core.crud import fail, ok
from core.i18n import tr_fmt

from .models import Guest, Reservation

BLOCKING = ("pending", "confirmed", "checked_in")
Q2 = Decimal("0.01")


def _date(v, label):
    try:
        return date.fromisoformat(str(v))
    except ValueError:
        raise ValueError(f"Choose a valid {label} date.")


# ------------------------------------------------------------------ availability + pricing
def availability(org, hotel, ci, co, adults=1, children=0, exclude=None):
    """Room types for a hotel and dates: free rooms, capacity fit and price. Booked-but-unassigned stays use up a type's pool."""
    from hotels.models import Room, RoomType
    today = date.today()
    busy = Reservation.objects.filter(organization=org, hotel=hotel, status__in=BLOCKING, check_in__lt=co, check_out__gt=ci)
    if exclude:
        busy = busy.exclude(pk=exclude)
    busy_rooms = set(busy.exclude(room__isnull=True).values_list("room_id", flat=True))
    pooled = Counter(busy.filter(room__isnull=True).values_list("room_type_id", flat=True))
    blocked = ("out_of_order",) if ci > today else ("out_of_order", "maintenance")
    rooms = Room.objects.filter(organization=org, hotel=hotel).exclude(status__in=blocked).order_by("floor", "number")
    out = []
    for rt in RoomType.objects.filter(organization=org, hotel=hotel).order_by("base_rate"):
        free = [r for r in rooms if r.room_type_id == rt.pk and r.pk not in busy_rooms]
        left = len(free) - pooled.get(rt.pk, 0)
        out.append({"id": rt.pk, "name": rt.name, "bed_type": rt.bed_type, "max_occupancy": rt.max_occupancy, "amenities": rt.amenities, "rate": float(rt.base_rate),
                    "available": max(left, 0), "fits": adults + children <= rt.max_occupancy,
                    "rooms": [{"id": r.pk, "number": r.number, "floor": r.floor} for r in free] if left > 0 else []})
    return out


def make_quote(org, room_type, ci, co, code=""):
    nights = max((co - ci).days, 1)
    rate = Decimal(room_type.base_rate)
    subtotal = (rate * nights).quantize(Q2)
    disc, msg = bs.find_discount(org, "room", subtotal, nights, code)
    disc_amt = disc.amount_for(subtotal) if disc else Decimal("0")
    tax_rate = Decimal(org.tax_rate)
    tax = ((subtotal - disc_amt) * tax_rate / 100).quantize(Q2)
    return {"nights": nights, "rate": rate, "subtotal": subtotal, "discount": disc, "discount_amount": disc_amt, "discount_message": msg,
            "tax_rate": tax_rate, "tax": tax, "total": subtotal - disc_amt + tax}


def _quote_json(q):
    d = q["discount"]
    return {"nights": q["nights"], "rate": float(q["rate"]), "subtotal": float(q["subtotal"]), "discount_name": d.name if d else "", "discount_label": d.label if d else "",
            "discount_amount": float(q["discount_amount"]), "discount_error": q["discount_message"], "tax_rate": float(q["tax_rate"]), "tax": float(q["tax"]), "total": float(q["total"])}


# ------------------------------------------------------------------ wizard pages + JSON API
@require("front_office", "manage")
def wizard(request):
    from hotels.models import Hotel
    org = request.org
    today = date.today()
    return render(request, "hospitality/wizard.html", {
        "hotels": Hotel.objects.filter(organization=org, is_active=True), "guests": Guest.objects.filter(organization=org).order_by("last_name", "first_name")[:500],
        "sources": Reservation.SOURCE, "methods": Payment.METHODS, "today": today, "tomorrow": today + timedelta(days=1),
        "mode": "new" if request.GET.get("mode") == "new" else "existing", "pre_guest": request.GET.get("guest", ""),
        "languages": Guest._meta.get_field("language").choices, "tax_rate": org.tax_rate})


@require("front_office", "manage")
def api_availability(request):
    from hotels.models import Hotel
    g = request.GET
    try:
        ci, co = _date(g.get("check_in"), "check-in"), _date(g.get("check_out"), "check-out")
        if co <= ci:
            raise ValueError("Check-out must be after check-in.")
        if ci < date.today():
            raise ValueError("Check-in can't be in the past.")
        hotel = get_object_or_404(Hotel, pk=g.get("hotel"), organization=request.org)
        adults, children = max(int(g.get("adults", 1)), 1), max(int(g.get("children", 0)), 0)
    except (ValueError, TypeError) as exc:
        return JsonResponse({"ok": False, "message": str(exc)}, status=400)
    return JsonResponse({"ok": True, "types": availability(request.org, hotel, ci, co, adults, children, exclude=g.get("exclude")), "nights": max((co - ci).days, 1)})


@require("front_office", "manage")
def api_quote(request):
    from hotels.models import RoomType
    g = request.GET
    try:
        ci, co = _date(g.get("check_in"), "check-in"), _date(g.get("check_out"), "check-out")
        rt = get_object_or_404(RoomType, pk=g.get("room_type"), organization=request.org)
    except ValueError as exc:
        return JsonResponse({"ok": False, "message": str(exc)}, status=400)
    return JsonResponse({"ok": True, **_quote_json(make_quote(request.org, rt, ci, co, g.get("code", "")))})


def _clean_guest(org, data):
    if data.get("mode") == "existing":
        g = Guest.objects.filter(organization=org, pk=data.get("id")).first()
        if not g:
            raise ValueError("Choose a guest.")
        return g, False
    first, last = (data.get("first_name") or "").strip(), (data.get("last_name") or "").strip()
    if not first or not last:
        raise ValueError("Enter the guest's first and last name.")
    email = (data.get("email") or "").strip()
    if email:
        try:
            validate_email(email)
        except ValidationError:
            raise ValueError("Enter a valid email address.")
    lang = data.get("language") or ""
    return Guest(organization=org, first_name=first[:60], last_name=last[:60], email=email, phone=(data.get("phone") or "")[:30], nationality=(data.get("nationality") or "")[:60],
                 id_number=(data.get("id_number") or "")[:60], vip=bool(data.get("vip")), notes=(data.get("notes") or "")[:1000], language=lang if lang in dict(Guest._meta.get_field("language").choices) else ""), True


@require("front_office", "manage")
@require_POST
def api_submit(request):
    from hotels.models import Hotel, Room, RoomType
    org = request.org
    try:
        body = json.loads(request.body)
        guest, new_guest = _clean_guest(org, body.get("guest") or {})
        st = body.get("stay") or {}
        pr = body.get("pricing") or {}
        ci, co = _date(st.get("check_in"), "check-in"), _date(st.get("check_out"), "check-out")
        if co <= ci:
            raise ValueError("Check-out must be after check-in.")
        if ci < date.today():
            raise ValueError("Check-in can't be in the past.")
        hotel = Hotel.objects.filter(organization=org, pk=st.get("hotel")).first()
        rt = RoomType.objects.filter(organization=org, pk=st.get("room_type"), hotel=hotel).first() if hotel else None
        if not rt:
            raise ValueError("Choose a hotel and a room type.")
        adults, children = max(int(st.get("adults") or 1), 1), max(int(st.get("children") or 0), 0)
        if adults + children > rt.max_occupancy:
            raise ValueError(f"{rt.name} sleeps at most {rt.max_occupancy} guests.")
        deposit = Decimal(str(pr.get("deposit") or 0)).quantize(Q2)
        if deposit < 0:
            raise ValueError("The deposit can't be negative.")
        method = pr.get("pay_method") or "cash"
        if deposit > 0 and method not in dict(Payment.METHODS):
            raise ValueError("Choose a payment method.")
        if deposit > 0 and method.startswith("momo") and not (pr.get("pay_phone") or "").strip():
            raise ValueError("Enter the mobile money number.")
        if deposit > 0:
            bs.check_reference(pr.get("pay_ref"))
    except (ValueError, TypeError, ArithmeticError) as exc:
        return fail(str(exc) or "Please check the form.")
    except json.JSONDecodeError:
        return fail("Bad request")

    q = make_quote(org, rt, ci, co, pr.get("discount_code", ""))
    if pr.get("discount_code") and not q["discount"]:
        return fail(q["discount_message"] or "That discount code isn't valid.")
    if deposit > q["total"]:
        return fail("The deposit can't be more than the booking total.")
    free = next((t for t in availability(org, hotel, ci, co, adults, children) if t["id"] == rt.pk), None)
    if not free or free["available"] <= 0:
        return fail("No rooms of this type are free for those dates any more. Please pick another.")
    mode, room = st.get("room_mode", "auto"), None
    if mode == "pick":
        room = Room.objects.filter(organization=org, pk=st.get("room"), room_type=rt).first()
        if not room or room.pk not in {r["id"] for r in free["rooms"]}:
            return fail("That room was just taken. Please choose another.")
    elif mode == "auto" and free["rooms"]:
        room = Room.objects.get(pk=free["rooms"][0]["id"])

    with transaction.atomic():
        # Serialise bookings per hotel and re-check inside the lock, so two simultaneous requests can't take the same room.
        type(hotel).objects.select_for_update().filter(pk=hotel.pk).first()
        again = next((t for t in availability(org, hotel, ci, co, adults, children) if t["id"] == rt.pk), None)
        if not again or again["available"] <= 0:
            return fail("No rooms of this type are free for those dates any more. Please pick another.")
        if room is not None and room.pk not in {r["id"] for r in again["rooms"]}:
            return fail("That room was just taken. Please choose another.")
        if new_guest:
            guest.save()
        res = Reservation.objects.create(organization=org, guest=guest, hotel=hotel, room_type=rt, room=room, check_in=ci, check_out=co, adults=adults, children=children,
                                         status="confirmed", source=pr.get("source") if pr.get("source") in dict(Reservation.SOURCE) else "direct", rate=q["rate"],
                                         deposit=deposit, special_requests=(pr.get("special_requests") or "")[:1000], discount=q["discount"])
        inv = bs.ensure_folio(res)
        bs.redeem(q["discount"])
        redirect_url, pay = reverse("hospitality:reservations_list"), None
        if deposit > 0:
            if method == "paystack":
                try:
                    pay, redirect_url = bs.start_online_payment(inv, deposit)
                except Exception as exc:
                    transaction.set_rollback(True)
                    return fail(str(exc) or "Could not start the online payment.", 502)
            else:
                bs.record_payment(inv, deposit, method, (pr.get("pay_phone") or "").strip(), (pr.get("pay_ref") or "").strip())
    if body.get("send_email", True) and guest.email:
        from notifications import mail
        mail.send_booking(res)
    return ok(tr_fmt("Booking {code} created for {guest}.", code=res.code, guest=guest.full_name), redirect=redirect_url, code=res.code)


# ------------------------------------------------------------------ check-in
@require("front_office", "manage")
@require_POST
def check_in(request, pk):
    r = get_object_or_404(Reservation.objects.select_related("guest", "hotel"), pk=pk, organization=request.org)
    if r.status not in ("pending", "confirmed"):
        return fail("Only pending or confirmed reservations can be checked in.")
    if r.check_in > date.today():
        return fail(tr_fmt("Arrival date is {date}. Early check-in isn't allowed.", date=r.check_in.strftime("%d %b %Y")))
    from hotels.models import Room
    room = r.room if r.room and r.room.status == "available" else \
        Room.objects.filter(organization=request.org, room_type=r.room_type, status="available").exclude(reservation__status="checked_in").first()
    if not room:
        return fail("No clean, available room of this type. Check housekeeping.")
    r.room, r.status, r.checked_in_at = room, "checked_in", timezone.now()
    r.save()
    room.status = "occupied"
    room.save(update_fields=["status", "updated_at"])
    bs.ensure_folio(r)
    from notifications import mail
    mail.send_checkin(r)
    return ok(tr_fmt("{guest} checked into {room}.", guest=r.guest, room=room))


# ------------------------------------------------------------------ check-out (folio page + completion)
def _res(request, pk):
    return get_object_or_404(Reservation.objects.select_related("guest", "hotel", "room", "room_type"), pk=pk, organization=request.org)


@require("front_office", "view")
def checkout_page(request, pk):
    from billing.views import PAY
    r = _res(request, pk)
    if r.status == "checked_out":
        summary = bs.folio_summary(r, apply_penalty=False)
    elif r.status == "checked_in":
        summary = bs.folio_summary(r)
    else:
        return render(request, "403.html", {"message": "This guest is not checked in."}, status=409)
    return render(request, "hospitality/checkout.html", {
        "r": r, "s": summary, "inv": summary["invoice"], "fee": summary["fee"], "std": bs.standard_checkout_dt(r), "effective": bs.effective_checkout_dt(r),
        "pay_url": PAY.url("create") + f"?invoice={summary['invoice'].pk}&amount={max(summary['balance'], 0)}", "done": r.status == "checked_out",
        "can_manage": can(request.user, "front_office", "manage"), "can_waive": request.user.can_delete, "tz_now": timezone.now()})


@require("front_office", "manage")
@require_POST
def check_out(request, pk):
    from housekeeping.models import HousekeepingTask
    r = _res(request, pk)
    if r.status != "checked_in":
        return fail("Guest is not checked in.")
    s = bs.folio_summary(r)
    if s["unbilled"]:
        return fail("Add the restaurant / laundry orders to the final bill (or pay them) before check-out.")
    if s["balance"] > Decimal("0.01"):
        return fail(tr_fmt("Settle the outstanding balance of GH₵{balance} before check-out.", balance=f"{s['balance']:,.2f}"))
    r.status, r.checked_out_at = "checked_out", timezone.now()
    r.save()
    if r.room:
        r.room.status = "dirty"
        r.room.save(update_fields=["status", "updated_at"])
        HousekeepingTask.objects.create(organization=r.organization, room=r.room, task_type="checkout_clean", priority="high",
                                        due_at=timezone.now() + timedelta(hours=2), notes=f"Auto-created at check-out of {r.code}")
    r.guest.loyalty_points = (r.guest.loyalty_points or 0) + int(r.total / 10)
    r.guest.save(update_fields=["loyalty_points", "updated_at"])
    inv = s["invoice"]
    inv.refresh_status()
    from notifications import mail
    mail.send_checkout(r)
    return ok(tr_fmt("Checked out. Invoice {number} is settled.", number=inv.number), redirect=reverse("hospitality:checkout_page", args=[r.pk]))


@require("front_office", "manage")
@require_POST
def approve_late(request, pk):
    """Front desk grants a later check-out time (no late fee until then)."""
    r = _res(request, pk)
    if r.status != "checked_in":
        return fail("Guest is not checked in.")
    try:
        hh, mm = (int(x) for x in request.POST.get("until", "").split(":")[:2])
        until = timezone.make_aware(datetime.combine(r.check_out, datetime.min.time().replace(hour=hh, minute=mm)))
    except (ValueError, TypeError):
        return fail("Enter a valid time.")
    if until <= bs.standard_checkout_dt(r):
        return fail("The approved time must be later than the normal check-out time.")
    r.late_checkout_until = until
    r.save()
    return ok(tr_fmt("Late check-out approved until {time}.", time=until.strftime("%H:%M")), reload=True)


@require("front_office", "manage")
@require_POST
def waive_late(request, pk):
    r = _res(request, pk)
    if not request.user.can_delete:
        return fail("Only a manager or administrator can waive a late check-out fee.", 403)
    if r.status != "checked_in":
        return fail("Guest is not checked in.")
    undo = request.POST.get("undo") == "1" or request.GET.get("undo") == "1"      # the page's "restore" button uses ?undo=1
    r.late_fee_waived = not undo
    r.late_fee_note = (request.POST.get("note") or f"Waived by {request.user.display_name}")[:200] if r.late_fee_waived else ""
    r.save()
    return ok("Late check-out fee waived." if r.late_fee_waived else "Late check-out fee restored.", reload=True)


@require("front_office", "manage")
@require_POST
def bill_services(request, pk):
    """Add every unbilled restaurant / laundry order of this stay to the final bill."""
    r = _res(request, pk)
    orders, laundry = bs.unbilled_services(r)
    for o in orders:
        bs.bill_order(o)
    for l in laundry:
        bs.bill_laundry(l)
    return ok(tr_fmt("{n} service(s) added to the final bill.", n=len(orders) + len(laundry)), reload=True)
