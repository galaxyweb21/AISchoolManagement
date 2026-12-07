from core.crud import Crud, register

from .models import AuditLog

CFGS = [register(Crud(model=AuditLog, slug="log", app="audit", title="Log entry", plural="Audit Trail", icon="bi-shield-check", section="Administration",
                      columns=["created_at", "user", "action", "model", "object_repr", "ip"], search=["object_repr", "model", "user__username"],
                      filters=["action"], select_related=["user"], order_by="-created_at", allow_create=False, allow_edit=False, allow_delete=False))]
