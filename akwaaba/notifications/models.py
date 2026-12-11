from django.db import models

from core.fields import JSONTextField
from core.models import TenantModel


class Notification(TenantModel):
    """In-app alert for one user. `title`/`body` are English templates with {placeholders}; they are translated when shown."""
    LEVEL = [("info", "Info"), ("success", "Success"), ("warning", "Warning"), ("danger", "Alert")]
    user = models.ForeignKey("accounts.User", on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=30, blank=True)
    level = models.CharField(max_length=10, choices=LEVEL, default="info")
    title = models.CharField(max_length=250)
    body = models.TextField(blank=True)
    params = JSONTextField()
    link = models.CharField(max_length=200, blank=True)
    key = models.CharField(max_length=120, blank=True, db_index=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at", "-id"]

    def render(self):
        from core.i18n import tr
        def fill(t):
            try:
                return tr(t).format(**self.params)
            except (KeyError, IndexError, ValueError):
                return t
        return fill(self.title), fill(self.body)

    def __str__(self):
        return self.title


class EmailLog(TenantModel):
    """Outbox: every email is stored first, sent in the background, and retried if the internet / SMTP server is unavailable."""
    STATUS = [("pending", "Pending"), ("sent", "Sent"), ("failed", "Failed"), ("skipped", "Gave up")]
    to_email = models.EmailField("To")
    subject = models.CharField(max_length=250)
    kind = models.CharField(max_length=30, blank=True)
    lang = models.CharField(max_length=5, blank=True)
    body_text = models.TextField(blank=True, editable=False)
    body_html = models.TextField(blank=True, editable=False)
    attach_invoice_id = models.PositiveIntegerField(null=True, blank=True, editable=False)
    attach_spec = models.CharField(max_length=60, blank=True, editable=False)     # "receipt:<payment id>" · "pricelist:<kind>:<hotel id>"
    status = models.CharField(max_length=10, choices=STATUS, default="pending")
    attempts = models.PositiveSmallIntegerField(default=0)
    error = models.CharField(max_length=300, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    next_attempt_at = models.DateTimeField(null=True, blank=True, db_index=True, editable=False)   # back-off / lease; null = due now

    class Meta:
        ordering = ["-created_at", "-id"]

    def __str__(self):
        return f"{self.subject} → {self.to_email}"
