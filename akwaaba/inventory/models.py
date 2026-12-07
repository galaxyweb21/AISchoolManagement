from decimal import Decimal

from django.db import models

from core.models import TenantModel


class Supplier(TenantModel):
    name = models.CharField(max_length=120)
    contact_person = models.CharField(max_length=100, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    lead_time_days = models.PositiveSmallIntegerField(default=7)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name


class InventoryItem(TenantModel):
    CATEGORY = [("linen", "Linen"), ("amenities", "Guest amenities"), ("food", "Food & beverage"),
                ("cleaning", "Cleaning"), ("maintenance", "Maintenance"), ("equipment", "Equipment"),
                ("other", "Other")]
    name = models.CharField(max_length=120)
    sku = models.CharField(max_length=40, blank=True)
    category = models.CharField(max_length=15, choices=CATEGORY, default="other")
    unit = models.CharField(max_length=20, default="pcs")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    reorder_level = models.DecimalField(max_digits=10, decimal_places=2, default=10)
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    supplier = models.ForeignKey(Supplier, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        ordering = ["name"]

    @property
    def stock_value(self):
        return self.quantity * self.unit_cost

    @property
    def stock_status(self):
        if self.quantity <= 0:
            return "out_of_order"
        return "pending" if self.quantity <= self.reorder_level else "available"

    def __str__(self):
        return self.name


class StockMovement(TenantModel):
    TYPES = [("in", "Stock in"), ("out", "Stock out"), ("adjustment", "Adjustment (±)")]
    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, related_name="movements")
    movement_type = models.CharField(max_length=12, choices=TYPES, default="out")
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    note = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def save(self, *a, **k):
        new = self.pk is None
        super().save(*a, **k)
        if new:
            q = Decimal(self.quantity)
            delta = q if self.movement_type in ("in", "adjustment") else -q
            self.item.quantity = self.item.quantity + delta
            self.item.save(update_fields=["quantity", "updated_at"])

    def __str__(self):
        return f"{self.item} {self.movement_type} {self.quantity}"
