from django.db import models

from core.models import TenantModel


class AIInsight(TenantModel):
    CATEGORY = [("revenue", "Revenue"), ("operations", "Operations"), ("guest", "Guest experience"),
                ("events", "Events"), ("inventory", "Inventory"), ("risk", "Risk & anomalies")]
    SEVERITY = [("info", "Info"), ("success", "Opportunity"), ("warning", "Warning"), ("critical", "Critical")]
    category = models.CharField(max_length=15, choices=CATEGORY)
    severity = models.CharField(max_length=10, choices=SEVERITY, default="info")
    title = models.CharField(max_length=200)
    detail = models.TextField(blank=True)
    link = models.CharField(max_length=200, blank=True)
    is_read = models.BooleanField(default=False)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.title
