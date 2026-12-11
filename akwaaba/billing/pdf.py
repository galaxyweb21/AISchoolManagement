from io import BytesIO

from django.conf import settings
from django.core import signing
from django.template.loader import render_to_string
from django.urls import reverse
from xhtml2pdf import pisa

RECEIPT_SALT = "akwaaba.receipt"


def _pdf(template, ctx):
    buf = BytesIO()
    pisa.CreatePDF(render_to_string(template, ctx), dest=buf, encoding="utf-8")
    return buf.getvalue()


def invoice_pdf_bytes(inv):
    return _pdf("billing/invoice_pdf.html", {"inv": inv, "org": inv.organization, "payments": inv.payments.filter(status="success")})


def receipt_token(p):
    return signing.dumps(p.pk, salt=RECEIPT_SALT)


def receipt_verify_url(p):
    return settings.SITE_URL.rstrip("/") + reverse("billing:receipt_verify", args=[receipt_token(p)])


def _qr(url):
    import segno
    return segno.make(url, error="m").png_data_uri(scale=4, border=1, dark="#111827")


def receipt_context(p):
    inv = p.invoice
    paid, balance = p.balance_after()
    purpose = f"Invoice {inv.number}"
    if inv.reservation_id:
        r = inv.reservation
        purpose = f"Stay {r.code} · {r.check_in:%d %b} – {r.check_out:%d %b %Y}" + (f" · Room {r.room.number}" if r.room_id else "")
    elif inv.event_id:
        purpose = f"Event · {inv.event.name}"
    org = p.organization
    return {"address_line": ", ".join(x for x in (org.address, org.city) if x), "p": p, "inv": inv, "org": org, "paid_to_date": paid, "balance_after": balance, "settled": balance <= 0, "purpose": purpose,
            "received_from": inv.customer_name or (inv.guest.full_name if inv.guest_id else "Customer"), "verify_url": receipt_verify_url(p),
            "qr": _qr(receipt_verify_url(p))}


def receipt_pdf_bytes(p):
    return _pdf("billing/receipt_pdf.html", receipt_context(p))
