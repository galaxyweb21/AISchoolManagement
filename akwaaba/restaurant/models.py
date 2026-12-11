from decimal import Decimal

from django.db import models

from core.models import TenantModel


class MenuCategory(TenantModel):
    name = models.CharField(max_length=80)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "menu categories"

    def __str__(self):
        return self.name


def menu_image_path(instance, filename):
    return f"menu/org_{instance.organization_id}/{filename}"


class MenuItem(TenantModel):
    category = models.ForeignKey(MenuCategory, on_delete=models.PROTECT)
    name = models.CharField(max_length=120)
    description = models.CharField(max_length=255, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    cost = models.DecimalField("Food cost", max_digits=10, decimal_places=2, default=0)
    image = models.ImageField("Photo", upload_to=menu_image_path, blank=True)
    emoji = models.CharField("Emoji (shown when there is no photo)", max_length=8, blank=True, default="🍽️")
    prep_minutes = models.PositiveSmallIntegerField(default=15)
    is_vegetarian = models.BooleanField(default=False)
    is_available = models.BooleanField(default=True)

    class Meta:
        ordering = ["category", "name"]

    @property
    def margin(self):
        return self.price - self.cost

    @property
    def hue(self):
        """Stable 0-359 colour for the gradient shown behind the emoji when there is no photo."""
        return sum(ord(c) * (i + 3) for i, c in enumerate(self.name)) % 360

    def __str__(self):
        return self.name


class RestaurantTable(TenantModel):
    STATUS = [("free", "Free"), ("occupied", "Occupied"), ("reserved", "Reserved")]
    number = models.CharField(max_length=10)
    seats = models.PositiveSmallIntegerField(default=4)
    status = models.CharField(max_length=10, choices=STATUS, default="free")

    class Meta:
        ordering = ["number"]

    def __str__(self):
        return f"Table {self.number}"


class Order(TenantModel):
    TYPES = [("dine_in", "Dine-in"), ("room_service", "Room service"), ("takeaway", "Takeaway"), ("banquet", "Banquet")]
    STATUS = [("open", "Open"), ("preparing", "Preparing"), ("served", "Served"), ("billed", "Billed"),
              ("paid", "Paid"), ("cancelled", "Cancelled")]
    FLOW = ["open", "preparing", "served"]
    code = models.CharField(max_length=20, blank=True, editable=False)
    order_type = models.CharField(max_length=15, choices=TYPES, default="dine_in")
    table = models.ForeignKey(RestaurantTable, on_delete=models.SET_NULL, null=True, blank=True)
    room = models.ForeignKey("hotels.Room", on_delete=models.SET_NULL, null=True, blank=True)
    guest = models.ForeignKey("hospitality.Guest", on_delete=models.SET_NULL, null=True, blank=True)
    status = models.CharField(max_length=12, choices=STATUS, default="open")
    notes = models.CharField(max_length=255, blank=True)
    reservation = models.ForeignKey("hospitality.Reservation", on_delete=models.SET_NULL, null=True, blank=True, editable=False, related_name="orders")
    invoice = models.ForeignKey("billing.Invoice", on_delete=models.SET_NULL, null=True, blank=True, editable=False, related_name="orders")

    class Meta:
        ordering = ["-created_at"]

    @property
    def total(self):
        return sum((i.amount for i in self.items.all()), Decimal("0"))

    @property
    def billing(self):
        return "on final bill" if self.invoice_id else "unbilled"

    def save(self, *a, **k):
        if self.guest_id and not self.reservation_id:
            from hospitality.models import Reservation
            self.reservation = Reservation.objects.filter(organization=self.organization, guest_id=self.guest_id, status="checked_in").first()
        super().save(*a, **k)
        if not self.code:
            self.code = f"ORD-{self.pk:05d}"
            super().save(update_fields=["code"])

    def __str__(self):
        return self.code or "Order"


class OrderItem(TenantModel):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items")
    menu_item = models.ForeignKey(MenuItem, on_delete=models.PROTECT)
    quantity = models.PositiveSmallIntegerField(default=1)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0, blank=True,
                                help_text="Leave 0 to use menu price")

    @property
    def amount(self):
        return self.price * self.quantity

    def save(self, *a, **k):
        if not self.price:
            self.price = self.menu_item.price
        super().save(*a, **k)

    def __str__(self):
        return f"{self.quantity}× {self.menu_item}"
