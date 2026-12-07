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
        return self.get_response(request)
