from django.db import models
from django.utils import timezone

from core.models import TenantModel


class HousekeepingTask(TenantModel):
    TYPES = [("checkout_clean", "Check-out clean"), ("daily", "Daily service"), ("deep_clean", "Deep clean"),
             ("turndown", "Turndown"), ("inspection", "Inspection")]
    PRIORITY = [("low", "Low"), ("normal", "Normal"), ("high", "High"), ("urgent", "Urgent")]
    STATUS = [("pending", "Pending"), ("in_progress", "In progress"), ("done", "Done"), ("verified", "Verified")]
    room = models.ForeignKey("hotels.Room", on_delete=models.CASCADE, related_name="hk_tasks")
    task_type = models.CharField(max_length=20, choices=TYPES, default="daily")
    assigned_to = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True)
    priority = models.CharField(max_length=10, choices=PRIORITY, default="normal")
    status = models.CharField(max_length=15, choices=STATUS, default="pending")
    due_at = models.DateTimeField(null=True, blank=True)
    notes = models.CharField(max_length=255, blank=True)
    ai_priority_score = models.FloatField("AI score", default=0, editable=False)
    completed_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ["-ai_priority_score", "due_at"]

    def save(self, *a, **k):
        if self.status in ("done", "verified") and not self.completed_at:
            self.completed_at = timezone.now()
        super().save(*a, **k)

    def __str__(self):
        return f"{self.get_task_type_display()} · {self.room}"


class MaintenanceRequest(TenantModel):
    PRIORITY = [("low", "Low"), ("normal", "Normal"), ("high", "High"), ("urgent", "Urgent")]
    STATUS = [("open", "Open"), ("in_progress", "In progress"), ("resolved", "Resolved")]
    room = models.ForeignKey("hotels.Room", on_delete=models.SET_NULL, null=True, blank=True)
    title = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    priority = models.CharField(max_length=10, choices=PRIORITY, default="normal")
    status = models.CharField(max_length=15, choices=STATUS, default="open")
    reported_by = models.CharField(max_length=100, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
