from django.db import models


class TimeStamped(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class TenantManager(models.Manager):
    """Default manager: inside a signed-in user's request it only ever returns that user's organization's rows (see organization.tenant)."""

    def get_queryset(self):
        from organization import tenant
        qs = super().get_queryset()
        state = tenant.get()
        if state is tenant.UNSET:
            return qs
        return qs.filter(organization_id=state) if state != tenant.NO_ORG else qs.none()


class TenantModel(TimeStamped):
    """Every business record belongs to exactly one organization (multi-tenant)."""
    organization = models.ForeignKey("organization.Organization", on_delete=models.CASCADE,
                                     related_name="+", editable=False)

    objects = TenantManager()
    unscoped = models.Manager()            # deliberately unfiltered – use sparingly (cross-organization jobs, platform admin)

    class Meta:
        abstract = True

    def save(self, *a, **k):
        from django.core.exceptions import PermissionDenied

        from organization import tenant
        state = tenant.get()
        if state is not tenant.UNSET and self.organization_id and self.organization_id != state:
            raise PermissionDenied("Refusing to save a record that belongs to another organization.")
        super().save(*a, **k)


class Translation(TenantModel):
    """Organization-level override of a UI string for one language (edited in Administration → Languages)."""
    language = models.CharField(max_length=5)
    source = models.CharField(max_length=300)
    text = models.CharField(max_length=500)

    class Meta:
        unique_together = [("organization", "language", "source")]

    def __str__(self):
        return f"{self.language}: {self.source}"
