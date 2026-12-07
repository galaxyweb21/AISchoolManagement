from django.db import models

from core.models import TenantModel


class LaundryPriceItem(TenantModel):
    CATEGORY = [("garment", "Guest garment"), ("linen", "House linen")]
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=10, choices=CATEGORY, default="garment")
    price = models.DecimalField("Price per piece", max_digits=8, decimal_places=2)

    class Meta:
        ordering = ["category", "name"]

    def __str__(self):
        return self.name


class LaundryOrder(TenantModel):
    TYPES = [("guest", "Guest laundry"), ("house", "House linen")]
    STATUS = [("collected", "Collected"), ("washing", "Washing"), ("drying", "Drying"), ("ironing", "Ironing"),
              ("ready", "Ready"), ("delivered", "Delivered")]
    FLOW = ["collected", "washing", "drying", "ironing", "ready", "delivered"]
    reference = models.CharField(max_length=20, blank=True, editable=False)
    order_type = models.CharField(max_length=10, choices=TYPES, default="guest")
    guest = models.ForeignKey("hospitality.Guest", on_delete=models.SET_NULL, null=True, blank=True)
    room = models.ForeignKey("hotels.Room", on_delete=models.SET_NULL, null=True, blank=True)
    description = models.CharField(max_length=255, blank=True)
    pieces = models.PositiveIntegerField(default=1)
    weight_kg = models.DecimalField(max_digits=6, decimal_places=2, default=0)
    express = models.BooleanField(default=False)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    status = models.CharField(max_length=12, choices=STATUS, default="collected")
    due_at = models.DateTimeField(null=True, blank=True)
    reservation = models.ForeignKey("hospitality.Reservation", on_delete=models.SET_NULL, null=True, blank=True, editable=False, related_name="laundry_orders")
    invoice = models.ForeignKey("billing.Invoice", on_delete=models.SET_NULL, null=True, blank=True, editable=False, related_name="laundry_orders")

    class Meta:
        ordering = ["-created_at"]

    @property
    def billing(self):
        return "on final bill" if self.invoice_id else "unbilled"

    def save(self, *a, **k):
        if self.guest_id and not self.reservation_id:
            from hospitality.models import Reservation
            self.reservation = Reservation.objects.filter(organization=self.organization, guest_id=self.guest_id, status="checked_in").first()
        super().save(*a, **k)
        if not self.reference:
            self.reference = f"LDY-{self.pk:05d}"
            super().save(update_fields=["reference"])

    def __str__(self):
        return self.reference or "Laundry order"
