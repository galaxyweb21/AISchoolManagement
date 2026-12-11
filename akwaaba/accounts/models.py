from django.contrib.auth.models import AbstractUser
from django.db import models

from core.models import TenantModel  # noqa: E402


def user_avatar_path(instance, filename):
    return f"avatars/org_{instance.organization_id or 0}/user_{instance.pk}/{filename}"


class User(AbstractUser):
    ROLES = [("admin", "Administrator"), ("manager", "General Manager"), ("front_desk", "Front Desk"),
             ("housekeeping", "Housekeeping"), ("restaurant", "Restaurant / F&B"), ("finance", "Finance"),
             ("events", "Events Coordinator")]
    organization = models.ForeignKey("organization.Organization", on_delete=models.CASCADE, null=True, blank=True,
                                     related_name="members", editable=False)
    role = models.CharField(max_length=20, choices=ROLES, default="front_desk")
    phone = models.CharField(max_length=30, blank=True)
    language = models.CharField(max_length=5, blank=True, editable=False)
    email_notifications = models.BooleanField("Receive email alerts", default=True)

    # NEW FIELD
    avatar = models.ImageField(upload_to=user_avatar_path, null=True, blank=True)

    @property
    def can_delete(self):
        return self.is_superuser or self.role in ("admin", "manager")

    @property
    def display_name(self):
        return self.get_full_name() or self.username

    def __str__(self):
        return self.display_name


class RolePermission(TenantModel):
    """Per-organization override of the default role matrix (see accounts.permissions)."""
    LEVEL = [("none", "No access"), ("view", "View only"), ("manage", "Manage")]
    role = models.CharField(max_length=20)
    module = models.CharField(max_length=30)
    level = models.CharField(max_length=10, choices=LEVEL)

    class Meta:
        unique_together = [("organization", "role", "module")]

    def __str__(self):
        return f"{self.role}:{self.module}={self.level}"