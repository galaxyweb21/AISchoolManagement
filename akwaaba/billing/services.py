"""Folios, service charges, discounts, payments and late check-out fees."""
from datetime import date, datetime, time
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from .models import Discount, Invoice, InvoiceItem, LateCheckoutPolicy, LateCheckoutTier, Payment

PENNY = Decimal("0.01")


# ------------------------------------------------------------------ discounts
def find_discount(org, scope, amount, nights=0, code="", on=None):
    """(discount | None, message). A typed code wins; otherwise the best automatic promotion is used."""
    on = on or date.today()
    amount = Decimal(amount or 0)
    qs = Discount.objects.filter(organization=org, is_active=True)
    code = (code or "").strip()
    if code:
        d = qs.filter(code__iexact=code).first()
        if not d:
            return None, "That discount code isn't valid."
        ok_, why = d.is_valid(scope, on, amount, nights)
        return (d, "") if ok_ else (None, why)
    best, best_amt = None, Decimal(0)
    for d in qs.filter(auto_apply=True):
        if d.is_valid(scope, on, amount, nights)[0]:
            a = d.amount_for(amount)
            if a > best_amt:
                best, best_amt = d, a
    return best, ""


def redeem(discount):
    if discount:
        from django.db.models import F, Q
        qs = Discount.objects.filter(pk=discount.pk)
        # atomic increment; never past max_uses (0 / null = unlimited)
        qs.filter(Q(max_uses__isnull=True) | Q(max_uses=0) | Q(used_count__lt=F("max_uses"))).update(used_count=F("used_count") + 1)


# ------------------------------------------------------------------ folio
def _room_line(r):
    return f"Room {r.room.number if r.room_id else r.room_type.name} · {r.check_in:%d %b} – {r.check_out:%d %b}"


def ensure_folio(r, record_deposit=False):
    """The guest's running bill. Created at booking, topped up with services, settled before check-out."""
    inv = Invoice.objects.filter(organization=r.organization, reservation=r).first()
    if not inv:
        inv = Invoice.objects.create(organization=r.organization, reservation=r, guest=r.guest, customer_name=r.guest.full_name,
                                     customer_email=r.guest.email, status="sent", issue_date=date.today(), due_date=r.check_out,
                                     tax_rate=r.organization.tax_rate, discount=r.discount_amount, discount_ref=r.discount)
        if record_deposit and r.deposit:
            Payment.objects.create(organization=r.organization, invoice=inv, amount=r.deposit, method="cash", reference=f"DEP-{r.code}")
    room_item = inv.items.filter(category="room").first()
    if room_item:                                              # keep in step when dates / rate / room change
        if (room_item.quantity, room_item.unit_price) != (Decimal(r.nights), Decimal(r.rate)) or room_item.description != _room_line(r):
            room_item.quantity, room_item.unit_price, room_item.description = r.nights, r.rate, _room_line(r)
            room_item.save()
    else:
        InvoiceItem.objects.create(organization=r.organization, invoice=inv, category="room", quantity=r.nights, unit_price=r.rate, description=_room_line(r))
    if inv.discount != r.discount_amount and inv.status != "void":
        Invoice.objects.filter(pk=inv.pk).update(discount=r.discount_amount, discount_ref=r.discount)
        inv.refresh_from_db()
    return inv


def invoice_for_reservation(r):
    """Backwards-compatible name used by the seed data."""
    return ensure_folio(r, record_deposit=True)


def invoice_for_event(ev, record_deposit=True):
    inv = Invoice.objects.filter(organization=ev.organization, event=ev).first()
    if inv:
        return inv
    with transaction.atomic():
        inv = Invoice.objects.create(organization=ev.organization, event=ev, customer_name=ev.client_name, customer_email=ev.client_email,
                                     status="sent", tax_rate=ev.organization.tax_rate, discount=ev.discount_amount, discount_ref=ev.discount,
                                     due_date=ev.start.date())
        if ev.venue:
            InvoiceItem.objects.create(organization=ev.organization, invoice=inv, category="event", quantity=ev.venue_days,
                                       unit_price=ev.venue_rate, description=f"Venue hire – {ev.venue.name}")
        for v in ev.vendors.exclude(status="cancelled"):
            InvoiceItem.objects.create(organization=ev.organization, invoice=inv, category="event", quantity=1,
                                       unit_price=(v.cost * 120 / 100), description=f"{v.service} ({v.name})")
        if record_deposit and ev.deposit and not Payment.objects.filter(invoice=inv).exists():
            Payment.objects.create(organization=ev.organization, invoice=inv, amount=ev.deposit, method="bank", reference=f"DEP-EV{ev.pk}")
    return inv


# ------------------------------------------------------------------ services on the bill
def inhouse_reservation(guest):
    from hospitality.models import Reservation
    return Reservation.objects.filter(organization=guest.organization, guest=guest, status="checked_in").first()


def add_lines(res, org, lines, customer="Walk-in", guest=None, category="food"):
    """Add [(description, qty, unit_price)] to the in-house folio, or to a fresh invoice for walk-ins."""
    if res:
        inv = ensure_folio(res)
    else:
        inv = Invoice.objects.create(organization=org, guest=guest, customer_name=customer, status="sent", tax_rate=org.tax_rate)
    for desc, qty, price in lines:
        InvoiceItem.objects.create(organization=org, invoice=inv, category=category, quantity=qty, unit_price=price, description=desc)
    return inv


def bill_order(order):
    if order.invoice_id:
        return order.invoice
    res = order.reservation or (inhouse_reservation(order.guest) if order.guest_id else None)
    lines = [(f"{order.code} · {l.menu_item.name}", l.quantity, l.price) for l in order.items.select_related("menu_item")]
    inv = add_lines(res, order.organization, lines, customer=str(order.guest) if order.guest_id else f"Walk-in ({order.code})", guest=order.guest, category="food")
    order.invoice, order.reservation = inv, res
    order.save(update_fields=["invoice", "reservation", "updated_at"])
    return inv


def bill_laundry(lo):
    if lo.invoice_id:
        return lo.invoice
    res = lo.reservation or (inhouse_reservation(lo.guest) if lo.guest_id else None)
    desc = f"{lo.reference} · Laundry ({lo.pieces} pcs{', express' if lo.express else ''})"
    inv = add_lines(res, lo.organization, [(desc, 1, lo.price)], customer=str(lo.guest) if lo.guest_id else f"Laundry ({lo.reference})", guest=lo.guest, category="laundry")
    lo.invoice, lo.reservation = inv, res
    lo.save(update_fields=["invoice", "reservation", "updated_at"])
    return inv


def unbilled_services(res):
    """In-house orders / laundry for this stay that are not on a bill yet – they must be billed or paid before check-out."""
    orders = list(res.orders.filter(invoice__isnull=True).exclude(status="cancelled").prefetch_related("items"))
    laundry = list(res.laundry_orders.filter(invoice__isnull=True, price__gt=0))
    return orders, laundry


def check_reference(ref):
    """Transaction IDs are unique – refuse a reused one with a clear message instead of failing in the database."""
    ref = (ref or "").strip()
    if ref and Payment.objects.filter(reference=ref).exists():
        raise ValueError("This transaction ID has already been recorded.")
    return ref


def record_payment(invoice, amount, method="cash", phone="", reference="", status="success"):
    p = Payment.objects.create(organization=invoice.organization, invoice=invoice, amount=Decimal(amount), method=method,
                               payer_phone=phone, reference=reference or "", status=status)
    if status == "success":
        try:
            from notifications import mail
            mail.send_receipt(p)
        except Exception:  # never let email problems affect cashiering
            pass
    return p


def start_online_payment(invoice, amount=None):
    """Pending Paystack payment + the URL to send the payer to (live Paystack, or the built-in demo checkout)."""
    from . import paystack
    amount = Decimal(amount if amount is not None else invoice.balance).quantize(PENNY)
    if amount <= 0 or amount > invoice.balance + PENNY:
        raise ValueError("Enter an amount between 0.01 and the balance due.")
    p = Payment.objects.create(organization=invoice.organization, invoice=invoice, amount=amount, method="paystack", status="pending")
    try:
        return p, paystack.initialize(p, invoice.customer_email)
    except paystack.PaystackError as exc:
        p.status, p.gateway_response = "failed", str(exc)
        p.save()
        raise


# ------------------------------------------------------------------ late check-out
def late_policy_for(org, hotel=None):
    qs = LateCheckoutPolicy.objects.filter(organization=org)
    pol = (qs.filter(hotel=hotel).first() if hotel else None) or qs.filter(hotel__isnull=True).first() or qs.first()
    if not pol:
        pol = LateCheckoutPolicy.objects.create(organization=org)
        for mins, pct in LateCheckoutPolicy.DEFAULT_TIERS:
            LateCheckoutTier.objects.create(organization=org, policy=pol, from_minutes=mins, percent=pct)
    return pol


def standard_checkout_dt(res):
    t = res.hotel.check_out_time
    if isinstance(t, str):
        h, m = (int(x) for x in t.split(":")[:2])
        t = time(h, m)
    return timezone.make_aware(datetime.combine(res.check_out, t))


def effective_checkout_dt(res):
    std = standard_checkout_dt(res)
    return max(std, res.late_checkout_until) if res.late_checkout_until else std


def late_checkout_fee(res, now=None):
    """Late fee = tier % of the nightly rate (after a grace period), at least the minimum fee, never above the cap."""
    now = now or (res.checked_out_at if res.status == "checked_out" and res.checked_out_at else timezone.now())
    pol = late_policy_for(res.organization, res.hotel)
    deadline = effective_checkout_dt(res)
    late = max(int((now - deadline).total_seconds() // 60), 0)
    out = {"minutes_late": late, "deadline": deadline, "applies": False, "percent": Decimal(0), "amount": Decimal(0), "potential": Decimal(0),
           "waived": False, "reason": "", "policy": pol, "grace": pol.grace_minutes}
    if not pol.enabled:
        out["reason"] = "Late check-out fees are switched off."
        return out
    if late <= pol.grace_minutes:
        out["reason"] = "Within the free grace period." if late else "Not late."
        return out
    pct = Decimal(0)
    for t in pol.tiers.all():
        if late >= t.from_minutes:
            pct = Decimal(t.percent)
    pct = min(pct, Decimal(pol.cap_percent))
    cap = (Decimal(res.rate) * Decimal(pol.cap_percent) / 100).quantize(PENNY)
    amt = min(max((Decimal(res.rate) * pct / 100).quantize(PENNY), Decimal(pol.min_fee)), cap)
    out.update(applies=True, percent=pct, potential=amt, amount=amt)
    if res.late_fee_waived:
        out.update(waived=True, amount=Decimal(0), reason=res.late_fee_note or "Waived by management.")
    elif pol.waive_vip and res.guest.vip:
        out.update(waived=True, amount=Decimal(0), reason="VIP guests are exempt from late check-out fees.")
    return out


def apply_late_fee(res):
    """Keep exactly one penalty line on the folio in step with the current time (frozen once checked out)."""
    inv = ensure_folio(res)
    fee = late_checkout_fee(res)
    if res.status == "checked_out":
        return inv, fee
    item = inv.items.filter(category="penalty").first()
    if fee["amount"] > 0:
        h, m = divmod(fee["minutes_late"], 60)
        desc = f"Late check-out fee · {h}h{m:02d}m late ({fee['percent']:g}% of nightly rate)"
        if item:
            item.description, item.unit_price, item.quantity = desc, fee["amount"], 1
            item.save()
        else:
            InvoiceItem.objects.create(organization=res.organization, invoice=inv, category="penalty", quantity=1, unit_price=fee["amount"], description=desc)
    elif item:
        item.delete()
    return inv, fee


def folio_summary(res, apply_penalty=True):
    inv, fee = apply_late_fee(res) if apply_penalty else (ensure_folio(res), late_checkout_fee(res))
    inv.refresh_from_db()
    orders, laundry = unbilled_services(res)
    return {"invoice": inv, "items": list(inv.items.all()), "fee": fee, "orders": orders, "laundry": laundry, "unbilled": len(orders) + len(laundry),
            "balance": inv.balance, "can_checkout": not (orders or laundry) and inv.balance <= PENNY}
