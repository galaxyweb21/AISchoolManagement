from django.db import models
from django.utils.text import slugify

from core.models import TenantModel, TimeStamped


class Organization(TimeStamped):
    PLANS = [("trial", "Trial"), ("standard", "Standard"), ("enterprise", "Enterprise")]
    name = models.CharField(max_length=150)
    slug = models.SlugField(unique=True, blank=True)
    email = models.EmailField(blank=True)
    phone = models.CharField(max_length=30, blank=True)
    address = models.CharField(max_length=255, blank=True)
    city = models.CharField(max_length=80, blank=True)
    country = models.CharField(max_length=80, default="Ghana")
    currency = models.CharField(max_length=3, default="GHS")
    tax_rate = models.DecimalField("Tax rate (%)", max_digits=5, decimal_places=2, default=15)
    plan = models.CharField(max_length=20, choices=PLANS, default="trial")
    email_clients = models.BooleanField("Email guests (booking, check-in, check-out, invoices)", default=True)
    email_staff = models.BooleanField("Email staff alerts (check-out due, etc.)", default=True)
    public_price_lists = models.BooleanField("Public page where visitors request price lists by email", default=False)
    checkout_reminder_minutes = models.PositiveSmallIntegerField("Remind before check-out time (minutes)", default=120)
    is_active = models.BooleanField(default=True)

    def save(self, *a, **k):
        if not self.slug:
            base, n = slugify(self.name) or "org", 1
            self.slug = base
            while Organization.objects.filter(slug=self.slug).exclude(pk=self.pk).exists():
                n += 1
                self.slug = f"{base}-{n}"
        super().save(*a, **k)

    def __str__(self):
        return self.name


class Department(TenantModel):
    name = models.CharField(max_length=100)
    head_name = models.CharField(max_length=100, blank=True)
    description = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return self.name
