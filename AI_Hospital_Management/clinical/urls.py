from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    EncounterViewSet, DiagnosisViewSet, PrescriptionViewSet, VitalSignViewSet,
    encounter_list, encounter_detail, encounter_create,
    add_diagnosis, add_prescription, add_vitals, close_encounter,
    encounter_print, encounter_pdf,
)

app_name = "clinical"

router = DefaultRouter()
router.register("encounters-api", EncounterViewSet, basename="encounter")
router.register("diagnoses", DiagnosisViewSet, basename="diagnosis")
router.register("prescriptions", PrescriptionViewSet, basename="prescription")
router.register("vitals", VitalSignViewSet, basename="vitals")

urlpatterns = [
    # HTML
    path("encounters/", encounter_list, name="encounter_list"),
    path("encounters/new/", encounter_create, name="encounter_create"),
    path("encounters/from-appointment/<uuid:appointment_id>/", encounter_create, name="encounter_create_from_appt"),
    path("encounters/<uuid:pk>/", encounter_detail, name="encounter_detail"),
    path("encounters/<uuid:pk>/print/", encounter_print, name="encounter_print"),
    path("encounters/<uuid:pk>/pdf/", encounter_pdf, name="encounter_pdf"),
    path("encounters/<uuid:pk>/diagnosis/", add_diagnosis, name="add_diagnosis"),
    path("encounters/<uuid:pk>/prescription/", add_prescription, name="add_prescription"),
    path("encounters/<uuid:pk>/vitals/", add_vitals, name="add_vitals"),
    path("encounters/<uuid:pk>/close/", close_encounter, name="close_encounter"),

    # API
    path("api/", include(router.urls)),
]