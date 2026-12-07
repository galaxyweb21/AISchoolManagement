from django.db import models

from core.models import TenantModel


class Guest(TenantModel):
    first_name = models.CharField(max_length=60)
    last_name = models.CharField(max_length=60)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    nationality = models.CharField(max_length=60, blank=True)
    id_number = models.CharField("ID / passport", max_length=60, blank=True)
    vip = models.BooleanField("VIP", default=False)
    loyalty_points = models.PositiveIntegerField(default=0, blank=True, help_text="Optional – earned automatically at check-out")
    language = models.CharField("Preferred language (emails)", max_length=5, blank=True,
                                choices=[("", "Default"), ("en", "English"), ("fr", "Français"), ("ar", "العربية"), ("ha", "Hausa"),
                                         ("tw", "Twi"), ("ee", "Eʋegbe"), ("gaa", "Gã")])
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["last_name", "first_name"]

    def save(self, *a, **k):
        if self.loyalty_points is None:
            self.loyalty_points = 0
        super().save(*a, **k)

    @property
    def full_name(self):
        return f"{self.first_name} {self.last_name}"

    def __str__(self):
        return self.full_name


class Reservation(TenantModel):
    STATUS = [("pending", "Pending"), ("confirmed", "Confirmed"), ("checked_in", "Checked in"),
              ("checked_out", "Checked out"), ("cancelled", "Cancelled"), ("no_show", "No show")]
    SOURCE = [("direct", "Direct"), ("ota", "Online travel agent"), ("phone", "Phone"), ("walk_in", "Walk-in"),
              ("corporate", "Corporate"), ("event", "Event package")]
    code = models.CharField(max_length=20, blank=True, editable=False)
    guest = models.ForeignKey(Guest, on_delete=models.PROTECT, related_name="reservations")
    hotel = models.ForeignKey("hotels.Hotel", on_delete=models.PROTECT)
    room_type = models.ForeignKey("hotels.RoomType", on_delete=models.PROTECT)
    room = models.ForeignKey("hotels.Room", on_delete=models.SET_NULL, null=True, blank=True)
    check_in = models.DateField()
    check_out = models.DateField()
    adults = models.PositiveSmallIntegerField(default=1)
    children = models.PositiveSmallIntegerField(default=0)
    status = models.CharField(max_length=20, choices=STATUS, default="confirmed")
    source = models.CharField(max_length=20, choices=SOURCE, default="direct")
    rate = models.DecimalField("Nightly rate", max_digits=10, decimal_places=2, default=0, blank=True,
                               help_text="Leave 0 to use the room type's base rate")
    deposit = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    special_requests = models.TextField(blank=True)
    ai_noshow_risk = models.FloatField("No-show risk", default=0, editable=False)
    # --- stored pricing (recalculated on every save so nothing is calculated by hand) ---
    nights_count = models.PositiveSmallIntegerField(default=1, editable=False)
    room_total = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)
    discount = models.ForeignKey("billing.Discount", on_delete=models.SET_NULL, null=True, blank=True, editable=False, related_name="+")
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)
    grand_total = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)
    checked_in_at = models.DateTimeField(null=True, blank=True, editable=False)
    checked_out_at = models.DateTimeField(null=True, blank=True, editable=False)
    late_checkout_until = models.DateTimeField(null=True, blank=True, editable=False)
    late_fee_waived = models.BooleanField(default=False, editable=False)
    late_fee_note = models.CharField(max_length=200, blank=True, editable=False)

    class Meta:
        ordering = ["-check_in"]

    @property
    def nights(self):
        return self.nights_count or max((self.check_out - self.check_in).days, 1)

    @property
    def total(self):
        return self.room_total or (self.nights * self.rate)

    def recalculate(self):
        from decimal import Decimal
        q = Decimal("0.01")
        self.nights_count = max((self.check_out - self.check_in).days, 1)
        self.room_total = (Decimal(self.nights_count) * Decimal(self.rate or 0)).quantize(q)
        self.discount_amount = self.discount.amount_for(self.room_total) if self.discount_id else Decimal("0")
        tax = Decimal(self.organization.tax_rate) if self.organization_id else Decimal("0")
        self.tax_amount = ((self.room_total - self.discount_amount) * tax / 100).quantize(q)
        self.grand_total = self.room_total - self.discount_amount + self.tax_amount

    def clean(self):
        from django.core.exceptions import ValidationError
        if self.check_in and self.check_out and self.check_out <= self.check_in:
            raise ValidationError("Check-out must be after check-in.")

    def save(self, *a, **k):
        if not self.rate and self.room_type_id:
            self.rate = self.room_type.base_rate
        self.recalculate()
        super().save(*a, **k)
        if not self.code:
            self.code = f"RSV-{self.pk:05d}"
            super().save(update_fields=["code"])

    def __str__(self):
        return f"{self.code} · {self.guest}"


class GuestRequest(TenantModel):
    CATEGORY = [("housekeeping", "Housekeeping"), ("maintenance", "Maintenance"), ("room_service", "Room service"),
                ("concierge", "Concierge"), ("transport", "Transport"), ("other", "Other")]
    PRIORITY = [("low", "Low"), ("normal", "Normal"), ("high", "High"), ("urgent", "Urgent")]
    STATUS = [("open", "Open"), ("in_progress", "In progress"), ("resolved", "Resolved")]
    guest = models.ForeignKey(Guest, on_delete=models.CASCADE)
    reservation = models.ForeignKey(Reservation, on_delete=models.SET_NULL, null=True, blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY, default="other")
    description = models.TextField()
    priority = models.CharField(max_length=10, choices=PRIORITY, default="normal")
    status = models.CharField(max_length=15, choices=STATUS, default="open")

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_category_display()} – {self.guest}"


class Feedback(TenantModel):
    CHANNEL = [("in_stay", "In-stay"), ("post_stay", "Post-stay survey"), ("google", "Google"),
               ("tripadvisor", "TripAdvisor"), ("event", "Event survey")]
    guest = models.ForeignKey(Guest, on_delete=models.SET_NULL, null=True, blank=True)
    rating = models.PositiveSmallIntegerField(choices=[(i, f"{i} ★") for i in range(1, 6)], default=5)
    channel = models.CharField(max_length=20, choices=CHANNEL, default="post_stay")
    comment = models.TextField(blank=True)
    sentiment_score = models.FloatField(default=0, editable=False)
    sentiment_label = models.CharField(max_length=10, blank=True, editable=False)
    topics = models.CharField(max_length=200, blank=True, editable=False)

    class Meta:
        ordering = ["-created_at"]
        verbose_name_plural = "feedback"

    def save(self, *a, **k):
        from ai_engine.nlp import analyze
        if self.comment:
            r = analyze(self.comment, self.rating)
            self.sentiment_score, self.sentiment_label, self.topics = r["score"], r["label"], ", ".join(r["topics"])
        super().save(*a, **k)

    def __str__(self):
        return f"{self.rating}★ {self.comment[:30]}"
