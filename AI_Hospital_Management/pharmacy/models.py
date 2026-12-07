from django.db import models
from django.db import models, transaction
from django.core.exceptions import ValidationError
from core.models import TimeStampedModel


class Medicine(TimeStampedModel):
    name = models.CharField(max_length=150)
    generic_name = models.CharField(max_length=150, blank=True)
    category = models.CharField(max_length=80, blank=True)
    unit = models.CharField(max_length=20, default="tablet")
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    reorder_level = models.PositiveIntegerField(default=20)

    def __str__(self):
        return self.name


class MedicineBatch(TimeStampedModel):
    medicine = models.ForeignKey(Medicine, on_delete=models.CASCADE, related_name="batches")
    batch_number = models.CharField(max_length=60)
    expiry_date = models.DateField()
    quantity = models.PositiveIntegerField(default=0)


class Dispense(TimeStampedModel):
    prescription = models.ForeignKey(
        "clinical.Prescription", on_delete=models.CASCADE, related_name="dispenses"
    )
    batch = models.ForeignKey(MedicineBatch, on_delete=models.SET_NULL, null=True)
    quantity = models.PositiveIntegerField()
    dispensed_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)
    dispensed_at = models.DateTimeField(auto_now_add=True)

    def save(self, *args, **kwargs):
        creating = self.pk is None
        if creating and self.batch:
            # Lock the batch row to prevent double-dispensing in concurrent requests
            with transaction.atomic():
                batch = MedicineBatch.objects.select_for_update().get(pk=self.batch.pk)

                # Strict validation: Raise error instead of silently capping at 0
                if batch.quantity < self.quantity:
                    raise ValidationError(
                        f"Cannot dispense {self.quantity} units. Only {batch.quantity} available."
                    )

                # Deduct the exact amount
                batch.quantity -= self.quantity
                batch.save(update_fields=["quantity"])

                # Create the audit log
                StockLog.objects.create(
                    batch=batch,
                    change=-self.quantity,
                    reason=StockLog.Reason.DISPENSED,
                    note=f"Dispensed for prescription {self.prescription_id}",
                )

                self.batch = batch

        super().save(*args, **kwargs)


class StockLog(TimeStampedModel):
    class Reason(models.TextChoices):
        RESTOCK = "RESTOCK", "Restock"
        DISPENSED = "DISPENSED", "Dispensed"
        EXPIRED = "EXPIRED", "Expired"
        DAMAGED = "DAMAGED", "Damaged"
        ADJUSTMENT = "ADJUST", "Adjustment"

    batch = models.ForeignKey(MedicineBatch, on_delete=models.CASCADE, related_name="logs")
    change = models.IntegerField()  # positive = added, negative = removed
    reason = models.CharField(max_length=15, choices=Reason.choices)
    note = models.TextField(blank=True)