"""Stripe Checkout integration for online invoice payments.

Kept in its own module so the existing billing/views.py stays untouched -
this is purely additive. Wire STRIPE_SECRET_KEY, STRIPE_PUBLISHABLE_KEY and
STRIPE_WEBHOOK_SECRET via environment variables (see .env.example).
"""
import logging

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from .models import Invoice, Payment

logger = logging.getLogger("billing")

try:
    import stripe
except ImportError:
    stripe = None


def _configure_stripe():
    if stripe is None:
        raise RuntimeError("stripe package not installed")
    stripe.api_key = getattr(settings, "STRIPE_SECRET_KEY", "")
    if not stripe.api_key:
        raise RuntimeError("STRIPE_SECRET_KEY is not configured")
    return stripe


@login_required
def stripe_checkout(request, pk):
    """Create a Stripe Checkout Session for the outstanding balance of an invoice."""
    invoice = get_object_or_404(Invoice, pk=pk)

    if invoice.balance <= 0:
        return render(request, "billing/stripe_error.html", {
            "message": "This invoice has no outstanding balance.",
        })

    try:
        client = _configure_stripe()
        session = client.checkout.Session.create(
            mode="payment",
            payment_method_types=["card"],
            line_items=[{
                "price_data": {
                    "currency": getattr(settings, "STRIPE_CURRENCY", "usd"),
                    "unit_amount": int(invoice.balance * 100),
                    "product_data": {
                        "name": f"Invoice #{str(invoice.id)[:8]} — {invoice.patient.full_name}",
                    },
                },
                "quantity": 1,
            }],
            metadata={"invoice_id": str(invoice.id)},
            success_url=request.build_absolute_uri(
                reverse("billing:stripe_success", args=[invoice.id])
            ) + "?session_id={CHECKOUT_SESSION_ID}",
            cancel_url=request.build_absolute_uri(
                reverse("billing:invoice_detail", args=[invoice.id])
            ),
        )
    except Exception as exc:  # noqa: BLE001 - surface any Stripe/config error to the page
        logger.error("Stripe checkout session creation failed for invoice %s: %s", invoice.id, exc)
        return render(request, "billing/stripe_error.html", {"message": str(exc)})

    return redirect(session.url, permanent=False)


@login_required
def stripe_success(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    return render(request, "billing/stripe_success.html", {"invoice": invoice})


@csrf_exempt
@require_POST
def stripe_webhook(request):
    """Stripe calls this endpoint after a Checkout Session completes.

    On success we record a Payment against the invoice and update its status,
    so the rest of the app (invoice.balance, PDFs, dashboards) reflects the
    online payment automatically without any other code changes.
    """
    if stripe is None:
        return HttpResponseBadRequest("stripe package not installed")

    stripe.api_key = getattr(settings, "STRIPE_SECRET_KEY", "")
    webhook_secret = getattr(settings, "STRIPE_WEBHOOK_SECRET", "")
    payload = request.body
    sig_header = request.META.get("HTTP_STRIPE_SIGNATURE", "")

    try:
        if webhook_secret:
            event = stripe.Webhook.construct_event(payload, sig_header, webhook_secret)
        else:
            # Webhook secret not configured (e.g. local dev) - fall back to
            # parsing the payload directly. NOT safe for production.
            import json
            event = json.loads(payload)
    except (ValueError, Exception) as exc:  # noqa: BLE001
        logger.error("Stripe webhook signature/parse error: %s", exc)
        return HttpResponseBadRequest("Invalid payload")

    event_type = event.get("type") if isinstance(event, dict) else event["type"]
    data_object = (event.get("data", {}).get("object", {}) if isinstance(event, dict)
                   else event["data"]["object"])

    if event_type == "checkout.session.completed":
        invoice_id = (data_object.get("metadata") or {}).get("invoice_id")
        amount_total = (data_object.get("amount_total") or 0) / 100
        session_id = data_object.get("id", "")

        if invoice_id:
            try:
                invoice = Invoice.objects.get(pk=invoice_id)
            except Invoice.DoesNotExist:
                logger.warning("Stripe webhook: invoice %s not found", invoice_id)
                return HttpResponse(status=200)

            if not Payment.objects.filter(reference=session_id).exists():
                Payment.objects.create(
                    invoice=invoice,
                    amount=amount_total,
                    method=Payment.Method.CARD,
                    reference=session_id,
                )
                invoice.amount_paid = invoice.amount_paid + amount_total
                invoice.status = (
                    Invoice.Status.PAID if invoice.amount_paid >= invoice.total_amount
                    else Invoice.Status.PARTIAL
                )
                invoice.save(update_fields=["amount_paid", "status", "updated_at"])
                logger.info("Recorded Stripe payment of %s for invoice %s", amount_total, invoice_id)

    return HttpResponse(status=200)
