from django.db.models.signals import post_delete, post_save

from .models import InvoiceItem, payment_received


def _sync(sender, instance, **kw):
    inv = instance.invoice
    inv.recalc_discount()
    inv.refresh_status()


def _receipt(sender, instance, **kw):
    """Every successful payment (cash entered by staff, mobile money, Paystack…) gets its receipt number and a receipt email."""
    from django.conf import settings
    if instance.status == "success" and not getattr(settings, "SEEDING", False):
        try:
            from notifications import mail
            mail.send_receipt(instance)
        except Exception:      # never let email problems affect cashiering
            pass


def connect():
    payment_received.connect(_receipt, dispatch_uid="payment_receipt")
    post_save.connect(_sync, sender=InvoiceItem, dispatch_uid="invoice_item_saved")
    post_delete.connect(_sync, sender=InvoiceItem, dispatch_uid="invoice_item_deleted")
