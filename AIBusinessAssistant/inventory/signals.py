from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from .models import PurchaseItem


@receiver(post_save, sender=PurchaseItem)
@receiver(post_delete, sender=PurchaseItem)
def update_purchase_total(sender, instance, **kwargs):
    """
    Recompute the parent purchase's totals when a line item changes.

    FIX #8: calling calculate_totals() preserves purchase-level
    discount/tax. The old code set total_cost to the raw item-sum,
    which silently dropped purchase_discount and purchase_tax_percent
    on any single-item edit (e.g. from admin).
    """
    purchase = instance.purchase
    if not purchase:
        return
    purchase.calculate_totals()