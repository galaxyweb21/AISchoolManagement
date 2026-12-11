from . import tenant


class TenantMiddleware:
    """Attach the active organization to every request (`request.org`)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        org = None
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            org = user.organization
            if org is None and user.is_superuser:
                # `createsuperuser` makes users without a tenant – attach (or create) one so every page works.
                from .models import Organization
                org = Organization.objects.order_by("pk").first() or Organization.objects.create(name="My Hotel & Events")
                user.organization = org
                user.save(update_fields=["organization"])
        request.org = org
        # Scope every tenant query to this user's organization for the rest of the request. Anonymous pages stay unscoped, and so does the
        # platform operator in the Django admin (superuser), who legitimately works across organizations there.
        token = None
        if user is not None and user.is_authenticated and not (user.is_superuser and request.path.startswith("/admin/")):
            token = tenant.set_org(org)
        try:
            return self.get_response(request)
        finally:
            if token is not None:
                tenant.reset(token)
