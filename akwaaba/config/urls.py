from django.contrib import admin
from django.conf import settings
from django.urls import include, path, re_path
from core.media import protected_media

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
    path("price-lists/", include("pricelists.urls")),
    path("p/", include("pricelists.public_urls")),          # anonymous pages (no sign-in)
    path("audit/", include("audit.urls")),
    path("ai/", include("ai_engine.urls")),
    path("notifications/", include("notifications.urls")),
]
if not settings.USE_S3_MEDIA:
    # Uploaded photos: signed-in users only, tenant-scoped (core.media). With S3 the storage hands out expiring signed URLs instead.
    urlpatterns.append(re_path(r"^media/(?P<path>.*)$", protected_media))
