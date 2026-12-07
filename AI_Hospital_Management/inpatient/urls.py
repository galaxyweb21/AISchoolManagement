from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    WardViewSet, BedViewSet, AdmissionViewSet, BedTransferViewSet, DischargeSummaryViewSet,
    ward_board, admission_list, admission_detail, admission_discharge,
)

app_name = "inpatient"

router = DefaultRouter()
router.register("wards", WardViewSet, basename="ward")
router.register("beds", BedViewSet, basename="bed")
router.register("admissions-api", AdmissionViewSet, basename="admission")
router.register("transfers", BedTransferViewSet, basename="transfer")
router.register("discharge-summaries", DischargeSummaryViewSet, basename="discharge-summary")

urlpatterns = [
    # HTML
    path("", ward_board, name="ward_board"),
    path("admissions/", admission_list, name="admission_list"),
    path("admissions/<uuid:pk>/", admission_detail, name="admission_detail"),
    path("admissions/<uuid:pk>/discharge/", admission_discharge, name="admission_discharge"),

    # API
    path("api/", include(router.urls)),
]
