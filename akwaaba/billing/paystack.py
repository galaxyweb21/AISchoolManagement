"""Paystack integration. Live API when PAYSTACK_SECRET_KEY is set, built-in demo checkout otherwise."""
import hashlib
import hmac

import requests
from django.conf import settings
from django.urls import reverse


class PaystackError(Exception):
    pass


def _headers():
    return {"Authorization": f"Bearer {settings.PAYSTACK_SECRET_KEY}", "Content-Type": "application/json"}


def initialize(payment, email):
    """Returns the URL the customer should be sent to."""
    if settings.PAYSTACK_DEMO_MODE:
        return reverse("billing:paystack_demo", args=[payment.reference])
    body = {"email": email or "customer@example.com", "amount": int(payment.amount * 100), "reference": payment.reference,
            "currency": settings.PAYSTACK_CURRENCY, "callback_url": settings.SITE_URL + reverse("billing:paystack_callback"),
            "metadata": {"invoice": payment.invoice.number, "organization": payment.organization_id}}
    try:
        r = requests.post(f"{settings.PAYSTACK_BASE_URL}/transaction/initialize", json=body, headers=_headers(), timeout=20)
        data = r.json()
    except (requests.RequestException, ValueError) as exc:
        raise PaystackError("Could not reach Paystack.") from exc
    if not data.get("status"):
        raise PaystackError(data.get("message", "Paystack rejected the request."))
    return data["data"]["authorization_url"]


def verify(payment):
    """True/False after confirming status, amount and currency with Paystack."""
    if settings.PAYSTACK_DEMO_MODE:
        return payment.status == "success"
    try:
        r = requests.get(f"{settings.PAYSTACK_BASE_URL}/transaction/verify/{payment.reference}", headers=_headers(), timeout=20)
        d = r.json().get("data") or {}
    except (requests.RequestException, ValueError):
        return False
    return (d.get("status") == "success" and d.get("amount") == int(payment.amount * 100)
            and d.get("currency", settings.PAYSTACK_CURRENCY) == settings.PAYSTACK_CURRENCY)


def valid_signature(raw_body: bytes, signature: str) -> bool:
    if not settings.PAYSTACK_SECRET_KEY or not signature:
        return False
    digest = hmac.new(settings.PAYSTACK_SECRET_KEY.encode(), raw_body, hashlib.sha512).hexdigest()
    return hmac.compare_digest(digest, signature)
