from django.db import models
from core.models import TimeStampedModel


class LabTest(TimeStampedModel):
    name = models.CharField(max_length=150)
    code = models.CharField(max_length=40, unique=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    sample_type = models.CharField(max_length=60, blank=True)
    normal_min = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    normal_max = models.DecimalField(max_digits=10, decimal_places=3, null=True, blank=True)
    unit = models.CharField(max_length=20, blank=True)


class LabOrder(TimeStampedModel):
    class Status(models.TextChoices):
        ORDERED = "ORDERED", "Ordered"
        COLLECTED = "COLLECTED", "Sample Collected"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"

    encounter = models.ForeignKey("clinical.Encounter", on_delete=models.CASCADE, related_name="lab_orders")
    test = models.ForeignKey(LabTest, on_delete=models.PROTECT)
    ordered_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ORDERED)
    ordered_at = models.DateTimeField(auto_now_add=True)


class LabResult(TimeStampedModel):
    order = models.OneToOneField(LabOrder, on_delete=models.CASCADE, related_name="result")
    result_value = models.TextField()
    reference_range = models.CharField(max_length=120, blank=True)
    is_abnormal = models.BooleanField(default=False)
    ai_summary = models.TextField(blank=True)
    document = models.FileField(upload_to="lab_docs/", null=True, blank=True)
    reported_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)
    reported_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        test = self.order.test
        if test.normal_min is not None and test.normal_max is not None:
            try:
                val = float(self.result_value)
                self.is_abnormal = val < float(test.normal_min) or val > float(test.normal_max)
            except (TypeError, ValueError):
                self.is_abnormal = False
        super().save(*args, **kwargs)