from django.contrib.auth.signals import user_logged_in
from django.db.models.signals import post_delete, post_save

from .middleware import current

TRACKED = {"hotels", "hospitality", "event", "billing", "inventory", "housekeeping", "laundry", "restaurant", "organization", "accounts"}


def _log(action, instance):
    from .models import AuditLog
    user, org, ip = current()
    org_id = getattr(instance, "organization_id", None) or (org.pk if org else None)
    AuditLog.objects.create(organization_id=org_id, user=user, action=action, model=instance.__class__.__name__,
                            object_id=str(instance.pk), object_repr=str(instance)[:200], ip=ip)


def saved(sender, instance, created, raw=False, **kw):
    if raw or sender._meta.app_label not in TRACKED:
        return
    if not created and kw.get("update_fields") and set(kw["update_fields"]) <= {"code", "number", "reference", "updated_at", "language"}:
        return
    _log("create" if created else "update", instance)


def deleted(sender, instance, **kw):
    if sender._meta.app_label in TRACKED:
        _log("delete", instance)


def logged_in(sender, request, user, **kw):
    from .models import AuditLog
    AuditLog.objects.create(organization=user.organization, user=user, action="login", model="User", object_id=str(user.pk),
                            object_repr=user.username, ip=request.META.get("REMOTE_ADDR"))


def connect():
    post_save.connect(saved, dispatch_uid="audit_saved")
    post_delete.connect(deleted, dispatch_uid="audit_deleted")
    user_logged_in.connect(logged_in, dispatch_uid="audit_login")
