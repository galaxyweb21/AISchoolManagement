from django.db import models


class AuditLog(models.Model):
    ACTIONS = [("create", "Created"), ("update", "Updated"), ("delete", "Deleted"), ("login", "Login"),
               ("payment", "Payment"), ("ai", "AI action"), ("security", "Security"), ("pricelist", "Price list")]
    organization = models.ForeignKey("organization.Organization", on_delete=models.CASCADE, null=True, related_name="+")
    user = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True, related_name="+")
    action = models.CharField(max_length=10, choices=ACTIONS)
    model = models.CharField(max_length=60)
    object_id = models.CharField(max_length=30, blank=True)
    object_repr = models.CharField(max_length=200, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    changes_raw = models.TextField(blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.action} {self.model} {self.object_repr}"
