from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    PatientViewSet, EmergencyContactViewSet,
    html_list, html_detail, html_create,
)
from .views import (
    PatientViewSet, EmergencyContactViewSet,
    html_list, html_detail, html_create, patient_qr,
)

app_name = "patients"

router = DefaultRouter()
router.register("list", PatientViewSet, basename="patient")
router.register("emergency-contacts", EmergencyContactViewSet, basename="emergency-contact")

urlpatterns = [
    # HTML
    path("", html_list, name="list"),
    path("new/", html_create, name="create"),
    path("<uuid:pk>/", html_detail, name="detail"),

    # API
    path("api/", include(router.urls)),

    # inside urlpatterns:
    path("<uuid:pk>/qr/", patient_qr, name="qr"),
]