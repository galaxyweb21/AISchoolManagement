"""Outbox-style email: render → store → send in the background → retry later. Nothing here ever raises into a request."""
import logging
import re
import threading
from datetime import timedelta

from django.conf import settings
from django.core.mail import EmailMultiAlternatives, get_connection
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags

from config.version import VERSION
from core import i18n

from .models import EmailLog

log = logging.getLogger(__name__)


def text_for(lang, org, text):
    """English UI text → the language (catalog + organization overrides). Unknown text stays English."""
    if not lang or lang == "en":
        return text
    return i18n.get_table(lang, org.pk if org else None).get(text, text)


def queue(org, to, subject, template, ctx, kind="", lang="en", invoice=None):
    """Create the outbox record and start delivery. Returns the EmailLog (or None when there is nobody to email)."""
    if not to:
        return None
    try:
        html = render_to_string(f"emails/{template}.html", {**ctx, "org": org, "version": VERSION, "site": settings.SITE_URL})
        if lang and lang != "en":
            html = i18n.translate_html(html, i18n.get_table(lang, org.pk if org else None))
        text = re.sub(r"\n\s*\n+", "\n\n", strip_tags(html.split("</style>")[-1])).strip()
        rec = EmailLog.objects.create(organization=org, to_email=to, subject=subject[:250], kind=kind, lang=lang or "", body_text=text,
                                      body_html=html, attach_invoice_id=invoice.pk if invoice else None)
    except Exception as exc:               # a template / DB problem must never break check-in, billing, etc.
        log.warning("email not queued: %s", exc)
        return None
    if settings.EMAIL_ASYNC:
        threading.Thread(target=deliver, args=(rec.pk, True), daemon=True).start()
    else:
        deliver(rec.pk)
    return rec


def deliver(pk, threaded=False):
    """Try to send one outbox record. Offline / SMTP down → recorded as failed (silently) and retried later."""
    rec = None
    try:
        rec = EmailLog.objects.get(pk=pk)
        if rec.status in ("sent", "skipped"):
            return rec.status == "sent"
        msg = EmailMultiAlternatives(rec.subject, rec.body_text, settings.DEFAULT_FROM_EMAIL, [rec.to_email],
                                     connection=get_connection(timeout=settings.EMAIL_TIMEOUT))
        msg.attach_alternative(rec.body_html, "text/html")
        if rec.attach_invoice_id:
            from billing.models import Invoice
            from billing.pdf import invoice_pdf_bytes
            inv = Invoice.objects.filter(pk=rec.attach_invoice_id).first()
            if inv:
                msg.attach(f"{inv.number}.pdf", invoice_pdf_bytes(inv), "application/pdf")
        msg.send(fail_silently=False)
        rec.status, rec.sent_at, rec.error = "sent", timezone.now(), ""
        rec.attempts += 1
        rec.save(update_fields=["status", "sent_at", "error", "attempts", "updated_at"])
        return True
    except Exception as exc:
        log.info("email %s not delivered (will retry): %s", pk, exc)
        if rec is not None:
            try:
                rec.attempts += 1
                rec.status = "skipped" if rec.attempts >= settings.EMAIL_MAX_ATTEMPTS else "failed"
                rec.error = str(exc)[:300]
                rec.save(update_fields=["status", "attempts", "error", "updated_at"])
            except Exception:
                pass
        return False
    finally:
        if threaded:
            from django.db import close_old_connections
            close_old_connections()


def retry_failed(limit=15):
    """Re-send anything that failed while offline (called every few minutes by the scheduler)."""
    since = timezone.now() - timedelta(days=7)
    n = 0
    for rec in EmailLog.objects.filter(status__in=("pending", "failed"), attempts__lt=settings.EMAIL_MAX_ATTEMPTS, created_at__gte=since).order_by("created_at")[:limit]:
        n += deliver(rec.pk)
    return n


# ------------------------------------------------------------------ message builders
def _wants_client_mail(org, email):
    return bool(email) and org.email_clients


def _guest_lang(guest):
    return guest.language or "en"


def send_booking(res, force=False):
    from billing import services as bs
    g = res.guest
    if not (g.email and (force or res.organization.email_clients)):
        return None
    inv = bs.ensure_folio(res)
    lang = _guest_lang(g)
    return queue(res.organization, g.email, f"{text_for(lang, res.organization, 'Booking confirmed')} · {res.code}", "booking",
                 {"res": res, "guest": g, "inv": inv, "std_checkout": bs.standard_checkout_dt(res), "policy": bs.late_policy_for(res.organization, res.hotel)},
                 kind="booking", lang=lang, invoice=inv)


def send_checkin(res):
    g = res.guest
    if not _wants_client_mail(res.organization, g.email):
        return None
    from billing import services as bs
    lang = _guest_lang(g)
    return queue(res.organization, g.email, f"{text_for(lang, res.organization, 'Welcome')} · {res.code}", "checkin",
                 {"res": res, "guest": g, "std_checkout": bs.effective_checkout_dt(res), "policy": bs.late_policy_for(res.organization, res.hotel)},
                 kind="checkin", lang=lang)


def send_checkout(res):
    g = res.guest
    if not _wants_client_mail(res.organization, g.email):
        return None
    from billing import services as bs
    inv = bs.ensure_folio(res)
    lang = _guest_lang(g)
    return queue(res.organization, g.email, f"{text_for(lang, res.organization, 'Check-out complete')} · {inv.number}", "checkout",
                 {"res": res, "guest": g, "inv": inv, "items": list(inv.items.all()), "payments": list(inv.payments.filter(status="success"))},
                 kind="checkout", lang=lang, invoice=inv)


def send_invoice(inv, force=False):
    email = inv.customer_email or (inv.guest.email if inv.guest_id else "")
    if not email or not (force or inv.organization.email_clients):
        return None
    lang = _guest_lang(inv.guest) if inv.guest_id else "en"
    return queue(inv.organization, email, f"{text_for(lang, inv.organization, 'Invoice')} {inv.number}", "invoice",
                 {"inv": inv, "items": list(inv.items.all())}, kind="invoice", lang=lang, invoice=inv)


def send_receipt(p):
    inv = p.invoice
    email = inv.customer_email or (inv.guest.email if inv.guest_id else "")
    if not _wants_client_mail(inv.organization, email):
        return None
    lang = _guest_lang(inv.guest) if inv.guest_id else "en"
    return queue(inv.organization, email, f"{text_for(lang, inv.organization, 'Payment received')} · {p.reference}", "receipt",
                 {"p": p, "inv": inv}, kind="receipt", lang=lang)


def send_reminder(res, stage, fee=None):
    g = res.guest
    if not _wants_client_mail(res.organization, g.email):
        return None
    from billing import services as bs
    lang = _guest_lang(g)
    key = "Check-out reminder" if stage == "soon" else "Late check-out notice"
    return queue(res.organization, g.email, text_for(lang, res.organization, key), "reminder",
                 {"res": res, "guest": g, "stage": stage, "deadline": bs.effective_checkout_dt(res), "fee": fee or bs.late_checkout_fee(res),
                  "balance": bs.ensure_folio(res).balance}, kind="reminder", lang=lang)


def send_event(ev, inv=None):
    if not _wants_client_mail(ev.organization, ev.client_email):
        return None
    return queue(ev.organization, ev.client_email, f"{text_for('en', ev.organization, 'Event booking')} · {ev.name}", "event",
                 {"ev": ev, "inv": inv}, kind="event", invoice=inv)


def send_staff_alert(user, subject, body, link=""):
    org = user.organization
    if not (org and user.email and user.email_notifications and org.email_staff):
        return None
    lang = user.language or "en"
    return queue(org, user.email, subject, "alert", {"subject": subject, "body": body, "link": (settings.SITE_URL + link) if link else ""},
                 kind="alert", lang=lang)
