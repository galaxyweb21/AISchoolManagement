from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    AvailabilityViewSet, AppointmentViewSet, TriageViewSet,
    html_list, html_create, html_detail, html_check_in,
)

from .views import (
    AvailabilityViewSet, AppointmentViewSet, TriageViewSet,
    html_list, html_create, html_detail, html_check_in,
    html_mark_no_show, html_start, html_complete,
)

app_name = "appointments"

router = DefaultRouter()
router.register("availabilities", AvailabilityViewSet, basename="availability")
router.register("list-api", AppointmentViewSet, basename="appointment")
router.register("triage", TriageViewSet, basename="triage")

urlpatterns = [
    # HTML
    path("", html_list, name="list"),
    path("new/", html_create, name="create"),
    path("<uuid:pk>/", html_detail, name="detail"),
    path("<uuid:pk>/check-in/", html_check_in, name="check_in"),

    # API
    path("api/", include(router.urls)),

    path("<uuid:pk>/no-show/", html_mark_no_show, name="no_show"),
    path("<uuid:pk>/start/", html_start, name="start"),
    path("<uuid:pk>/complete/", html_complete, name="complete"),
]
