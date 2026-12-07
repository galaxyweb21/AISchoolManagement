from django.db import models
from django.utils import timezone
from core.models import TimeStampedModel


class Notification(TimeStampedModel):
    class Channel(models.TextChoices):
        EMAIL = "EMAIL", "Email"
        SMS = "SMS", "SMS"
        IN_APP = "IN_APP", "In-App"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        SENT = "SENT", "Sent"
        READ = "READ", "Read"
        FAILED = "FAILED", "Failed"

    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="notifications")
    channel = models.CharField(max_length=10, choices=Channel.choices, default=Channel.IN_APP)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    subject = models.CharField(max_length=150, blank=True)
    message = models.TextField()
    error_message = models.TextField(blank=True)
    # Legacy boolean, kept for backward compatibility with existing call sites.
    # New code should read/write `status` instead.
    sent = models.BooleanField(default=False)
    sent_at = models.DateTimeField(null=True, blank=True)

    def mark_sent(self):
        self.status = self.Status.SENT
        self.sent = True
        self.sent_at = timezone.now()
        self.save(update_fields=["status", "sent", "sent_at", "updated_at"])

    def mark_failed(self, error_message=""):
        self.status = self.Status.FAILED
        self.error_message = error_message[:2000]
        self.save(update_fields=["status", "error_message", "updated_at"])