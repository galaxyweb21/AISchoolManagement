from django.contrib import admin
from django.conf import settings
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("organization/", include("organization.urls")),
    path("hotels/", include("hotels.urls")),
    path("hospitality/", include("hospitality.urls")),
    path("events/", include("event.urls")),
    path("billing/", include("billing.urls")),
    path("inventory/", include("inventory.urls")),
    path("housekeeping/", include("housekeeping.urls")),
    path("laundry/", include("laundry.urls")),
    path("restaurant/", include("restaurant.urls")),
    path("reports/", include("reports.urls")),
    path("audit/", include("audit.urls")),
    path("ai/", include("ai_engine.urls")),
    path("notifications/", include("notifications.urls")),
    # Uploaded menu photos. Fine for a single server; for scale put MEDIA on S3/Cloudinary/a persistent disk.
    re_path(r"^media/(?P<path>.*)$", serve, {"document_root": settings.MEDIA_ROOT}),
]
