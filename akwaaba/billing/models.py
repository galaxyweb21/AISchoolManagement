import uuid
from datetime import date, timedelta
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db import models
from django.dispatch import Signal
from django.utils import timezone

from core.models import TenantModel

Q2 = Decimal("0.01")


def _due():
    return date.today() + timedelta(days=7)


def _in_30():
    return date.today() + timedelta(days=30)


class Discount(TenantModel):
    """Promotion with a validity window. Applied automatically (best one wins) or by code."""
    KIND = [("percent", "Percentage (%)"), ("fixed", "Fixed amount (GH₵)")]
    SCOPE = [("all", "Everything"), ("room", "Room bookings"), ("event", "Events & venues"), ("food", "Restaurant"),
             ("laundry", "Laundry"), ("invoice", "Invoices")]
    name = models.CharField(max_length=120)
    code = models.CharField(max_length=30, blank=True, help_text="Guests/staff type this code. Leave blank for an automatic discount.")
    kind = models.CharField(max_length=10, choices=KIND, default="percent")
    value = models.DecimalField(max_digits=10, decimal_places=2)
    applies_to = models.CharField(max_length=10, choices=SCOPE, default="room")
    start_date = models.DateField(default=date.today)
    end_date = models.DateField("Expiry date", default=_in_30)
    min_amount = models.DecimalField("Minimum spend (GH₵)", max_digits=10, decimal_places=2, default=0, blank=True)
    min_nights = models.PositiveSmallIntegerField("Minimum nights (rooms)", default=0, blank=True)
    max_uses = models.PositiveIntegerField("Maximum uses (0 = unlimited)", default=0, blank=True)
    used_count = models.PositiveIntegerField(default=0, editable=False)
    auto_apply = models.BooleanField("Apply automatically when conditions are met", default=False)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["-start_date", "name"]

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError("The expiry date must be on or after the start date.")
        if self.value is not None and self.value <= 0:
            raise ValidationError("The discount value must be greater than zero.")
        if self.kind == "percent" and self.value is not None and self.value > 100:
            raise ValidationError("A percentage discount cannot exceed 100%.")

    @property
    def status(self):
        today = date.today()
        if not self.is_active:
            return "inactive"
        if self.max_uses and self.used_count >= self.max_uses:
            return "used_up"
        if today < self.start_date:
            return "scheduled"
        if today > self.end_date:
            return "expired"
        return "active"

    @property
    def label(self):
        return f"{self.value:g}%" if self.kind == "percent" else f"GH₵{self.value:,.2f}"

    def is_valid(self, scope="all", on=None, amount=0, nights=0):
        """(ok, reason) – reason explains why it can't be used."""
        on = on or date.today()
        if not self.is_active:
            return False, "This discount is switched off."
        if on < self.start_date:
            return False, f"This discount starts on {self.start_date:%d %b %Y}."
        if on > self.end_date:
            return False, f"This discount expired on {self.end_date:%d %b %Y}."
        if self.max_uses and self.used_count >= self.max_uses:
            return False, "This discount has reached its usage limit."
        if self.applies_to not in ("all", scope):
            return False, "This discount doesn't apply here."
        if amount < self.min_amount:
            return False, f"Minimum spend is GH₵{self.min_amount:,.2f}."
        if scope == "room" and nights < self.min_nights:
            return False, f"Minimum stay is {self.min_nights} nights."
        return True, ""

    def amount_for(self, base):
        base = Decimal(base or 0)
        amt = base * self.value / 100 if self.kind == "percent" else self.value
        return min(Decimal(amt), base).quantize(Q2)

    def __str__(self):
        return f"{self.name} ({self.label})"


class LateCheckoutPolicy(TenantModel):
    """Late check-out fee rules: grace period, tiers (% of the nightly rate), minimum fee and cap."""
    name = models.CharField(max_length=120, default="Standard late check-out policy")
    hotel = models.ForeignKey("hotels.Hotel", on_delete=models.CASCADE, null=True, blank=True, help_text="Leave empty to apply to every hotel")
    enabled = models.BooleanField(default=True)
    grace_minutes = models.PositiveSmallIntegerField("Free grace period (minutes)", default=30)
    min_fee = models.DecimalField("Minimum fee once the grace period ends (GH₵)", max_digits=10, decimal_places=2, default=0, blank=True)
    cap_percent = models.DecimalField("Maximum fee (% of nightly rate)", max_digits=5, decimal_places=2, default=100)
    waive_vip = models.BooleanField("Waive for VIP guests", default=False)
    notes = models.CharField(max_length=255, blank=True)

    DEFAULT_TIERS = [(0, 25), (120, 50), (240, 75), (360, 100)]

    class Meta:
        verbose_name_plural = "late check-out policies"

    def __str__(self):
        return self.name


class LateCheckoutTier(TenantModel):
    policy = models.ForeignKey(LateCheckoutPolicy, on_delete=models.CASCADE, related_name="tiers")
    from_minutes = models.PositiveIntegerField("From (minutes after check-out time)")
    percent = models.DecimalField("Fee (% of nightly rate)", max_digits=5, decimal_places=2)

    class Meta:
        ordering = ["from_minutes"]

    @property
    def window(self):
        h, m = divmod(self.from_minutes, 60)
        return f"+{h}h{m:02d}m" if m else f"+{h}h"

    def __str__(self):
        return f"{self.window} → {self.percent:g}%"


class Invoice(TenantModel):
    STATUS = [("draft", "Draft"), ("sent", "Sent"), ("partially_paid", "Partially paid"), ("paid", "Paid"),
              ("overdue", "Overdue"), ("void", "Void")]
    number = models.CharField(max_length=20, blank=True, editable=False)
    customer_name = models.CharField(max_length=150)
    customer_email = models.EmailField(blank=True)
    guest = models.ForeignKey("hospitality.Guest", on_delete=models.SET_NULL, null=True, blank=True)
    reservation = models.ForeignKey("hospitality.Reservation", on_delete=models.SET_NULL, null=True, blank=True)
    event = models.ForeignKey("event.Event", on_delete=models.SET_NULL, null=True, blank=True)
    issue_date = models.DateField(default=date.today)
    due_date = models.DateField(default=_due)
    status = models.CharField(max_length=20, choices=STATUS, default="draft")
    tax_rate = models.DecimalField("Tax %", max_digits=5, decimal_places=2, default=15)
    discount = models.DecimalField("Discount (GH₵)", max_digits=12, decimal_places=2, default=0, blank=True)
    discount_ref = models.ForeignKey(Discount, on_delete=models.SET_NULL, null=True, blank=True, related_name="+", verbose_name="Promotion")
    notes = models.TextField(blank=True)

    class Meta:
        ordering = ["-issue_date", "-id"]

    @property
    def subtotal(self):
        return sum((i.amount for i in self.items.all()), Decimal("0"))

    @property
    def discount_amount(self):
        return min(Decimal(self.discount or 0), self.subtotal)

    @property
    def tax_amount(self):
        return ((self.subtotal - self.discount_amount) * self.tax_rate / 100).quantize(Q2)

    @property
    def total(self):
        return self.subtotal - self.discount_amount + self.tax_amount

    @property
    def amount_paid(self):
        return sum((p.amount for p in self.payments.filter(status="success")), Decimal("0"))

    @property
    def balance(self):
        return self.total - self.amount_paid

    def recalc_discount(self):
        """Promotions chosen on the invoice itself follow the subtotal as lines are added. Room/event promotions
        were fixed when the booking was priced, so they are left alone."""
        d = self.discount_ref
        if d and d.applies_to in ("invoice", "all", "food", "laundry"):
            new = d.amount_for(self.subtotal)
            if new != self.discount:
                self.discount = new
                self.save(update_fields=["discount", "updated_at"])

    def refresh_status(self):
        if self.status == "void":
            return
        paid, total = self.amount_paid, self.total
        if total > 0 and paid >= total:
            new = "paid"
        elif paid > 0:
            new = "partially_paid"
        elif self.due_date < date.today() and self.status in ("sent", "overdue"):
            new = "overdue"
        else:
            new = self.status if self.status not in ("paid", "partially_paid") else "sent"
        if new != self.status:
            self.status = new
            self.save(update_fields=["status", "updated_at"])

    def save(self, *a, **k):
        super().save(*a, **k)
        if not self.number:
            self.number = f"INV-{timezone.now():%y%m}-{self.pk:05d}"
            super().save(update_fields=["number"])

    def __str__(self):
        return f"{self.number} · {self.customer_name}"


class InvoiceItem(TenantModel):
    CATEGORY = [("room", "Room"), ("food", "Food & beverage"), ("laundry", "Laundry"), ("event", "Event"),
                ("service", "Service"), ("penalty", "Late check-out fee"), ("other", "Other")]
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="items")
    description = models.CharField(max_length=200)
    category = models.CharField(max_length=10, choices=CATEGORY, default="service")
    quantity = models.DecimalField(max_digits=8, decimal_places=2, default=1)
    unit_price = models.DecimalField(max_digits=12, decimal_places=2)

    @property
    def amount(self):
        return (self.quantity * self.unit_price).quantize(Q2)

    def __str__(self):
        return self.description


payment_received = Signal()      # sent once a successful payment has its receipt number (receipts are emailed from here)


class Payment(TenantModel):
    """Offline (cash, mobile money, POS, bank, cheque) or online (Paystack: card / mobile money / bank)."""
    METHODS = [("cash", "Cash"), ("momo_mtn", "MTN Mobile Money"), ("momo_telecel", "Telecel Cash"), ("momo_at", "AirtelTigo Money"),
               ("momo", "Mobile money (other)"), ("card", "Card (POS terminal)"), ("bank", "Bank transfer"), ("cheque", "Cheque"),
               ("paystack", "Online – Paystack (card / mobile money)")]
    OFFLINE_METHODS = [m for m in METHODS if m[0] != "paystack"]
    STATUS = [("pending", "Pending"), ("success", "Success"), ("failed", "Failed")]
    invoice = models.ForeignKey(Invoice, on_delete=models.CASCADE, related_name="payments")
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    method = models.CharField(max_length=15, choices=METHODS, default="cash")
    payer_phone = models.CharField("Mobile money number", max_length=30, blank=True)
    reference = models.CharField("Transaction ID / reference", max_length=60, unique=True, blank=True,
                                 help_text="Mobile money or bank transaction ID. Leave blank to generate one.")
    status = models.CharField(max_length=10, choices=STATUS, default="success")
    paid_at = models.DateTimeField(null=True, blank=True)
    gateway_response = models.TextField(blank=True, editable=False)
    receipt_no = models.CharField("Receipt no.", max_length=24, blank=True, editable=False, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    @property
    def channel(self):
        return "online" if self.method == "paystack" else "offline"

    def clean(self):
        if self.method.startswith("momo") and not self.payer_phone and self.status == "success":
            raise ValidationError("Enter the mobile money number the payment came from.")

    def save(self, *a, **k):
        if not self.reference:
            self.reference = f"PAY-{uuid.uuid4().hex[:12].upper()}"
        if self.status == "success" and not self.paid_at:
            self.paid_at = timezone.now()
        super().save(*a, **k)
        if self.status == "success" and not self.receipt_no and self.pk:      # a receipt exists the moment a payment succeeds
            self.receipt_no = f"RCT-{(self.paid_at or timezone.now()):%y%m}-{self.pk:05d}"
            Payment.objects.filter(pk=self.pk).update(receipt_no=self.receipt_no)
        self.invoice.refresh_status()
        if self.status == "success":
            payment_received.send(Payment, instance=self)

    def balance_after(self):
        """(paid to date including this payment, balance still owing after it) – used on the receipt."""
        mine = (self.paid_at or self.created_at, self.pk)
        paid = sum((p.amount for p in self.invoice.payments.filter(status="success") if (p.paid_at or p.created_at, p.pk) <= mine), Decimal("0"))
        return paid, max(self.invoice.total - paid, Decimal("0"))

    def __str__(self):
        return self.reference
