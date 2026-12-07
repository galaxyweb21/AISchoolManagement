from django.core.exceptions import ValidationError
from django.db import models

from core.models import TenantModel


class Venue(TenantModel):
    name = models.CharField(max_length=120)
    hotel = models.ForeignKey("hotels.Hotel", on_delete=models.SET_NULL, null=True, blank=True)
    capacity = models.PositiveIntegerField(default=100)
    daily_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    location = models.CharField(max_length=150, blank=True)
    features = models.CharField(max_length=255, blank=True, help_text="Projector, stage, PA system…")
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.capacity} pax)"


class Event(TenantModel):
    TYPES = [("conference", "Conference"), ("wedding", "Wedding"), ("corporate", "Corporate"), ("concert", "Concert"),
             ("birthday", "Birthday / Party"), ("exhibition", "Exhibition"), ("gala", "Gala dinner"), ("other", "Other")]
    STATUS = [("inquiry", "Inquiry"), ("proposal", "Proposal"), ("confirmed", "Confirmed"),
              ("in_progress", "In progress"), ("completed", "Completed"), ("cancelled", "Cancelled")]
    name = models.CharField(max_length=160)
    event_type = models.CharField(max_length=20, choices=TYPES, default="conference")
    venue = models.ForeignKey(Venue, on_delete=models.SET_NULL, null=True, blank=True)
    client_name = models.CharField(max_length=120)
    client_email = models.EmailField(blank=True)
    client_phone = models.CharField(max_length=30, blank=True)
    start = models.DateTimeField()
    end = models.DateTimeField()
    expected_guests = models.PositiveIntegerField(default=50)
    budget = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    deposit = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=15, choices=STATUS, default="inquiry")
    notes = models.TextField(blank=True)
    # --- stored venue pricing (venue × days, discount, tax) – calculated automatically on save ---
    venue_days = models.PositiveSmallIntegerField(default=1, editable=False)
    venue_rate = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)
    venue_total = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)
    discount = models.ForeignKey("billing.Discount", on_delete=models.SET_NULL, null=True, blank=True, editable=False, related_name="+")
    discount_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)
    tax_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)
    quote_total = models.DecimalField(max_digits=12, decimal_places=2, default=0, editable=False)

    class Meta:
        ordering = ["start"]

    def recalculate(self):
        from decimal import Decimal
        q = Decimal("0.01")
        self.venue_days = max((self.end.date() - self.start.date()).days + 1, 1) if self.start and self.end else 1
        self.venue_rate = Decimal(self.venue.daily_rate) if self.venue_id else Decimal("0")
        self.venue_total = (self.venue_rate * self.venue_days).quantize(q)
        self.discount_amount = self.discount.amount_for(self.venue_total) if self.discount_id else Decimal("0")
        tax = Decimal(self.organization.tax_rate) if self.organization_id else Decimal("0")
        self.tax_amount = ((self.venue_total - self.discount_amount) * tax / 100).quantize(q)
        self.quote_total = self.venue_total - self.discount_amount + self.tax_amount

    def save(self, *a, **k):
        self.recalculate()
        super().save(*a, **k)

    @property
    def vendor_cost(self):
        return sum(v.cost for v in self.vendors.exclude(status="cancelled"))

    def clean(self):
        if self.start and self.end and self.end <= self.start:
            raise ValidationError("End must be after start.")

    def __str__(self):
        return self.name


class EventTask(TenantModel):
    STATUS = [("todo", "To do"), ("doing", "In progress"), ("done", "Done")]
    PRIORITY = [("low", "Low"), ("normal", "Normal"), ("high", "High"), ("urgent", "Urgent")]
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=200)
    assignee = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True)
    due_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=STATUS, default="todo")
    priority = models.CharField(max_length=10, choices=PRIORITY, default="normal")

    class Meta:
        ordering = ["due_date", "id"]

    def __str__(self):
        return self.title


class EventVendor(TenantModel):
    STATUS = [("requested", "Requested"), ("booked", "Booked"), ("paid", "Paid"), ("cancelled", "Cancelled")]
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="vendors")
    name = models.CharField(max_length=120)
    service = models.CharField(max_length=120, help_text="Catering, DJ, décor…")
    cost = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    status = models.CharField(max_length=12, choices=STATUS, default="requested")
    contact = models.CharField(max_length=120, blank=True)

    def __str__(self):
        return f"{self.name} ({self.service})"


class EventAttendee(TenantModel):
    TICKETS = [("general", "General"), ("vip", "VIP"), ("speaker", "Speaker"), ("staff", "Staff")]
    RSVP = [("invited", "Invited"), ("confirmed", "Confirmed"), ("declined", "Declined")]
    event = models.ForeignKey(Event, on_delete=models.CASCADE, related_name="attendees")
    name = models.CharField(max_length=120)
    email = models.EmailField(blank=True)
    ticket_type = models.CharField(max_length=10, choices=TICKETS, default="general")
    rsvp = models.CharField(max_length=10, choices=RSVP, default="invited")
    checked_in = models.BooleanField(default=False)

    def __str__(self):
        return self.name
