import json
from accounts.permissions import require
from datetime import date

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST
from xhtml2pdf import pisa

from core.crud import Crud, fail, inline, kpi, ok, register

from . import paystack

from . import services as bs
from .models import Discount, Invoice, InvoiceItem, LateCheckoutPolicy, LateCheckoutTier, Payment
from .services import late_policy_for


def inv_kpis(request, qs):
    invs = list(qs)
    billed = sum(float(i.total) for i in invs if i.status != "void")
    paid = sum(float(i.amount_paid) for i in invs)
    return [kpi("Invoices", len(invs), "bi-receipt"), kpi("Billed", round(billed), "bi-cash-stack", "primary", prefix="GH₵"),
            kpi("Collected", round(paid), "bi-check2-circle", "success", prefix="GH₵"),
            kpi("Outstanding", round(billed - paid), "bi-hourglass-split", "warning", prefix="GH₵"),
            kpi("Overdue", sum(i.status == "overdue" for i in invs), "bi-exclamation-octagon", "danger")]


ITEM = register(Crud(model=InvoiceItem, slug="invoice_items", app="billing", title="Line item", plural="Invoice Items", hidden=True,
                     fields=["invoice", "description", "category", "quantity", "unit_price"], hidden_fields=["invoice"],
                     columns=["description", "category", "quantity", "unit_price", "amount"]))


def _owing_invoice_choices(qs, org, instance):
    """Only show invoices that have a balance > 0 and are not voided."""
    from django.db.models import Q
    # Exclude paid, void, and draft invoices, and ensure there's an actual balance
    return qs.exclude(status__in=["paid", "void", "draft"]).filter(
        Q(status__in=["sent", "partially_paid", "overdue"])
    ).filter(Q(reservation__isnull=True) | Q(reservation__status__in=["pending", "confirmed", "checked_in"])).order_by("-issue_date")


PAY = register(Crud(model=Payment, slug="payments", app="billing", title="Payment", plural="Payments", icon="bi-credit-card-2-front",
                    section="Finance", fields=["invoice", "amount", "method", "payer_phone", "reference", "paid_at"], hidden_fields=["invoice"],
                    sections=[("Payment", ["invoice", "amount"]), ("How was it paid? (cash · mobile money · POS · bank)", ["method", "payer_phone", "reference", "paid_at"])],
                    columns=["receipt_no", "reference", "invoice", "amount", "method", "channel", "status", "paid_at"], search=["receipt_no", "reference", "invoice__number", "invoice__customer_name", "payer_phone"],
                    actions=[{"label": "Receipt", "url_name": "receipt_pdf", "icon": "bi-receipt-cutoff", "method": "get", "color": "success", "when": lambda p: p.status == "success"}],
                    filters=["method", "status"], select_related=["invoice"], order_by="-created_at",
                    choice_filters={"invoice": _owing_invoice_choices})) # <--- Changed this line


def _promo_choices(qs, org, instance):
    today = date.today()
    return qs.filter(is_active=True, start_date__lte=today, end_date__gte=today, applies_to__in=("invoice", "all", "food", "laundry"))


def inv_actions():
    return [{"label": "PDF", "url_name": "invoice_pdf", "icon": "bi-file-earmark-pdf", "method": "get", "color": "secondary"},
            {"label": "Email", "url_name": "email_invoice", "icon": "bi-envelope", "color": "secondary", "when": lambda o: bool(o.customer_email or (o.guest_id and o.guest.email))}]


INV = register(Crud(model=Invoice, slug="invoices", app="billing", sections=[("Customer", ["customer_name", "customer_email", "guest"]), ("Linked records", ["reservation", "event"]),
                    ("Billing", ["issue_date", "due_date", "status", "tax_rate", "discount_ref", "discount"]), ("Notes", ["notes"])], title="Invoice", plural="Invoices", icon="bi-receipt", section="Finance",
                    fields=["customer_name", "customer_email", "guest", "reservation", "event", "issue_date", "due_date", "status", "tax_rate", "discount_ref", "discount", "notes"],
                    columns=["number", "customer_name", "issue_date", "due_date", "status", "total", "balance"], select_related=["guest"],
                    search=["number", "customer_name", "customer_email"], filters=["status"], detail_url="invoice_detail", kpis=inv_kpis, actions=inv_actions(),
                    choice_filters={"discount_ref": _promo_choices}))


def disc_kpis(request, qs):
    c = lambda st: sum(1 for d in qs if d.status == st)
    return [kpi("Promotions", qs.count(), "bi-percent"), kpi("Active now", c("active"), "bi-lightning-charge", "success"), kpi("Scheduled", c("scheduled"), "bi-calendar-event", "warning"),
            kpi("Expired", c("expired") + c("used_up"), "bi-hourglass-bottom", "danger"), kpi("Times used", sum(d.used_count for d in qs), "bi-ticket-perforated", "primary")]


DISC = register(Crud(model=Discount, slug="discounts", app="billing", title="Discount", plural="Discounts", icon="bi-percent", section="Finance",
                     fields=["name", "code", "kind", "value", "applies_to", "start_date", "end_date", "min_amount", "min_nights", "max_uses", "auto_apply", "is_active"],
                     sections=[("Promotion", ["name", "code", "kind", "value"]), ("Where & when", ["applies_to", "start_date", "end_date"]), ("Conditions", ["min_amount", "min_nights", "max_uses"]), ("Options", ["auto_apply", "is_active"])],
                     columns=["name", "code", "label", "applies_to", "start_date", "end_date", "used_count", "auto_apply", "status"], search=["name", "code"], filters=["applies_to", "is_active"],
                     order_by="-start_date", kpis=disc_kpis, subtitle="Promotions with a start and expiry date – applied automatically or by code."))


def _policies(request):
    late_policy_for(request.org)
    return LateCheckoutPolicy.objects.filter(organization=request.org)


POLICY = register(Crud(model=LateCheckoutPolicy, slug="late_policy", app="billing", title="Policy", plural="Late Check-out Policy", icon="bi-clock-history", section="Finance",
                       fields=["name", "hotel", "enabled", "grace_minutes", "min_fee", "cap_percent", "waive_vip", "notes"], queryset=_policies, allow_delete=False,
                       sections=[("Policy", ["name", "hotel", "enabled"]), ("Rules", ["grace_minutes", "min_fee", "cap_percent", "waive_vip"]), ("Notes", ["notes"])],
                       columns=["name", "hotel", "enabled", "grace_minutes", "min_fee", "cap_percent", "waive_vip"], detail_url="policy_detail", order_by="id",
                       subtitle="Grace period + tiered fees (% of the nightly rate) charged automatically at check-out."))

TIER = register(Crud(model=LateCheckoutTier, slug="late_tiers", app="billing", title="Tier", plural="Late Check-out Tiers", hidden=True, fields=["policy", "from_minutes", "percent"],
                     hidden_fields=["policy"], columns=["window", "from_minutes", "percent"]))

CFGS = [INV, PAY, ITEM, DISC, POLICY, TIER]


@login_required
@require("billing", "view")
def invoice_detail(request, pk):
    inv = get_object_or_404(Invoice, pk=pk, organization=request.org)
    inv.refresh_status()
    return render(request, "billing/invoice_detail.html", {
        "inv": inv, "items": inline(request, ITEM, inv.items.all(), {"invoice": inv.pk}),
        "payments": inline(request, PAY, inv.payments.all(), {"invoice": inv.pk, "amount": inv.balance}),
        "demo": settings.PAYSTACK_DEMO_MODE})


@login_required
@require("billing", "view")
def api_invoice_details(request, pk):
    """Lightweight JSON endpoint used by the payment modal to show invoice total & balance."""
    inv = get_object_or_404(Invoice, pk=pk, organization=request.org)
    return JsonResponse({
        "number": inv.number,
        "customer": inv.customer_name,
        "total": float(inv.total),
        "balance": float(inv.balance),
        "status": inv.get_status_display(),
    })


def _pdf(request, template, ctx, filename):
    html = render_to_string(template, ctx, request=request)
    resp = HttpResponse(content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{filename}"'
    pisa.CreatePDF(html, dest=resp)
    return resp


@login_required
@require("billing", "view")
def invoice_pdf(request, pk):
    inv = get_object_or_404(Invoice, pk=pk, organization=request.org)
    return _pdf(request, "billing/invoice_pdf.html", {"inv": inv, "org": request.org, "payments": inv.payments.filter(status="success")},
                f"{inv.number}.pdf")


@login_required
@require("billing", "view")
def receipt_pdf(request, pk):
    from .pdf import receipt_pdf_bytes
    p = get_object_or_404(Payment.objects.select_related("invoice"), pk=pk, organization=request.org, status="success")
    resp = HttpResponse(receipt_pdf_bytes(p), content_type="application/pdf")
    resp["Content-Disposition"] = f'inline; filename="{p.receipt_no or p.reference}.pdf"'
    return resp


def receipt_verify(request, token):
    """Public page behind the receipt's QR code: confirms a receipt is genuine without exposing customer details."""
    from django.core import signing
    from django.http import Http404

    from .pdf import RECEIPT_SALT
    try:
        pk = signing.loads(token, salt=RECEIPT_SALT)
    except signing.BadSignature:
        raise Http404
    p = get_object_or_404(Payment.objects.select_related("invoice", "organization"), pk=pk, status="success")
    return render(request, "billing/receipt_verify.html", {"p": p, "org": p.organization})


@login_required
@require_POST
@require("billing", "manage")
def pay_online(request, pk):
    inv = get_object_or_404(Invoice, pk=pk, organization=request.org)
    if inv.balance <= 0:
        return fail("This invoice has no outstanding balance.")
    try:
        _, url = bs.start_online_payment(inv, request.POST.get("amount") or None)
    except ValueError as exc:
        return fail(str(exc))
    except paystack.PaystackError as exc:
        return fail(str(exc), 502)
    return ok("Redirecting to secure checkout…", redirect=url)


@login_required
@require_POST
@require("billing", "manage")
def email_invoice(request, pk):
    from notifications import mail
    inv = get_object_or_404(Invoice, pk=pk, organization=request.org)
    to = inv.customer_email or (inv.guest.email if inv.guest_id else "")
    if not to:
        return fail("This invoice has no email address.")
    mail.send_invoice(inv, force=True)
    return ok("Invoice queued for emailing. It is sent now, or automatically when the internet is back.")


def _settle(p, success, raw=""):
    """Settle a pending payment exactly once, even if the callback and the webhook arrive together."""
    with transaction.atomic():
        p = Payment.objects.select_for_update().get(pk=p.pk)
        if p.status != "pending":
            return
        _apply_settlement(p, success, raw)


def _apply_settlement(p, success, raw):
    p.status = "success" if success else "failed"
    p.paid_at = timezone.now() if success else None
    p.gateway_response = raw[:2000]
    p.save()
    if success:
        from notifications import mail
        mail.send_receipt(p)
    from audit.models import AuditLog
    AuditLog.objects.create(organization=p.organization, action="payment", model="Payment", object_id=p.pk,
                            object_repr=f"{p.reference} {p.status} GH₵{p.amount}")


@login_required
@require("billing", "manage")
def paystack_demo(request, reference):
    if not settings.PAYSTACK_DEMO_MODE:
        return HttpResponse(status=404)
    p = get_object_or_404(Payment, reference=reference, organization=request.org)
    if request.method == "POST":
        _settle(p, request.POST.get("outcome") == "success", "demo checkout")
        return redirect(f"{reverse('billing:paystack_callback')}?reference={reference}")
    return render(request, "billing/paystack_demo.html", {"p": p})


@login_required
@require("billing", "view")
def paystack_callback(request):
    p = get_object_or_404(Payment, reference=request.GET.get("reference") or request.GET.get("trxref"), organization=request.org)
    if p.status == "pending":
        _settle(p, paystack.verify(p), "verified via callback")
    (messages.success if p.status == "success" else messages.error)(
        request, f"Payment {p.reference} {'received – thank you!' if p.status == 'success' else 'was not completed.'}")
    return redirect("billing:invoice_detail", pk=p.invoice_id)


@csrf_exempt
@require_POST
def paystack_webhook(request):
    if not paystack.valid_signature(request.body, request.headers.get("x-paystack-signature", "")):
        return HttpResponse(status=400)
    try:
        event = json.loads(request.body)
    except ValueError:
        return HttpResponse(status=400)
    ref = (event.get("data") or {}).get("reference")
    p = Payment.objects.filter(reference=ref).first()
    if p and event.get("event") == "charge.success" and paystack.verify(p):
        _settle(p, True, request.body.decode()[:2000])
    return HttpResponse(status=200)


@login_required
@require("billing", "view")
def policy_detail(request, pk):
    from decimal import Decimal
    from hotels.models import RoomType
    pol = get_object_or_404(LateCheckoutPolicy, pk=pk, organization=request.org)
    try:
        rate = Decimal(request.GET.get("rate") or 0)
    except ArithmeticError:
        rate = Decimal(0)
    if rate <= 0:
        rt = RoomType.objects.filter(organization=request.org).order_by("base_rate").first()
        rate = Decimal(rt.base_rate) if rt else Decimal(500)
    tiers = list(pol.tiers.all())
    rows = []
    for i, t in enumerate(tiers):
        end = tiers[i + 1].from_minutes if i + 1 < len(tiers) else None
        pct = min(Decimal(t.percent), Decimal(pol.cap_percent))
        cap = rate * Decimal(pol.cap_percent) / 100
        fee = min(max(rate * pct / 100, Decimal(pol.min_fee)), cap).quantize(Decimal("0.01"))
        rows.append({"from": t.from_minutes, "to": end, "percent": pct, "fee": fee, "tier": t})
    return render(request, "billing/policy_detail.html", {"pol": pol, "rate": rate, "rows": rows, "tiers": inline(request, TIER, tiers, {"policy": pol.pk}), "cfg": POLICY})