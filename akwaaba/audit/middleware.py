import threading

_local = threading.local()


def current():
    return getattr(_local, "user", None), getattr(_local, "org", None), getattr(_local, "ip", None)


class AuditContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        u = getattr(request, "user", None)
        _local.user = u if u is not None and u.is_authenticated else None
        _local.org = getattr(request, "org", None)
        from django.conf import settings
        fwd = request.META.get("HTTP_X_FORWARDED_FOR", "") if getattr(settings, "TRUST_X_FORWARDED_FOR", False) else ""
        # Behind a trusted proxy the *last* hop it appended is reliable; the first entry is client-controlled.
        _local.ip = (fwd.split(",")[-1].strip() or None) if fwd else request.META.get("REMOTE_ADDR")
        try:
            return self.get_response(request)
        finally:
            _local.user = _local.org = _local.ip = None
