from django.db import models


class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class TenantModel(TimeStamped):
    """Every business record belongs to exactly one organization (multi-tenant)."""
    organization = models.ForeignKey("organization.Organization", on_delete=models.CASCADE,
                                     related_name="+", editable=False)

    class Meta:
        abstract = True


class Translation(TenantModel):
    """Organization-level override of a UI string for one language (edited in Administration → Languages)."""
    language = models.CharField(max_length=5)
    source = models.CharField(max_length=300)
    text = models.CharField(max_length=500)

    class Meta:
        unique_together = [("organization", "language", "source")]

    def __str__(self):
        return f"{self.language}: {self.source}"
