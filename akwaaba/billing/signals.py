from django.db.models.signals import post_delete, post_save

from .models import InvoiceItem


def _sync(sender, instance, **kw):
    inv = instance.invoice
    inv.recalc_discount()
    inv.refresh_status()


def connect():
    post_save.connect(_sync, sender=InvoiceItem, dispatch_uid="invoice_item_saved")
    post_delete.connect(_sync, sender=InvoiceItem, dispatch_uid="invoice_item_deleted")
