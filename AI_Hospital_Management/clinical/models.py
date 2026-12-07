from django.db import models
from core.models import TimeStampedModel
from simple_history.models import HistoricalRecords


class Encounter(TimeStampedModel):
    class Type(models.TextChoices):
        OUTPATIENT = "OP", "Outpatient"
        INPATIENT = "IP", "Inpatient"
        EMERGENCY = "ER", "Emergency"
        TELEMEDICINE = "TM", "Telemedicine"

    patient = models.ForeignKey("patients.Patient", on_delete=models.CASCADE, related_name="encounters")
    doctor = models.ForeignKey("accounts.DoctorProfile", on_delete=models.SET_NULL, null=True)
    appointment = models.OneToOneField(
        "appointments.Appointment", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="encounter",
    )
    encounter_type = models.CharField(max_length=2, choices=Type.choices, default=Type.OUTPATIENT)
    chief_complaint = models.TextField(blank=True)
    notes = models.TextField(blank=True)
    started_at = models.DateTimeField(auto_now_add=True)
    closed_at = models.DateTimeField(null=True, blank=True)

    history = HistoricalRecords()


class Diagnosis(TimeStampedModel):
    encounter = models.ForeignKey(Encounter, on_delete=models.CASCADE, related_name="diagnoses")
    icd10_code = models.CharField(max_length=10)
    description = models.CharField(max_length=255)
    is_primary = models.BooleanField(default=False)
    ai_suggested = models.BooleanField(default=False)
    approved_by_doctor = models.BooleanField(default=True)

    history = HistoricalRecords()


class Prescription(TimeStampedModel):
    encounter = models.ForeignKey(Encounter, on_delete=models.CASCADE, related_name="prescriptions")
    medicine_name = models.CharField(max_length=150)
    dosage = models.CharField(max_length=100)
    frequency = models.CharField(max_length=100)
    duration_days = models.PositiveIntegerField(default=1)
    instructions = models.TextField(blank=True)
    ai_flagged_interaction = models.BooleanField(default=False)
    approved_by_doctor = models.BooleanField(default=True)

    history = HistoricalRecords()


class VitalSign(TimeStampedModel):
    encounter = models.ForeignKey(Encounter, on_delete=models.CASCADE, related_name="vitals")
    temperature_c = models.DecimalField(max_digits=4, decimal_places=1, null=True, blank=True)
    heart_rate = models.PositiveIntegerField(null=True, blank=True)
    blood_pressure = models.CharField(max_length=10, blank=True)
    respiratory_rate = models.PositiveIntegerField(null=True, blank=True)
    oxygen_saturation = models.PositiveIntegerField(null=True, blank=True)
    recorded_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)

    history = HistoricalRecords()


class PrescriptionTemplate(TimeStampedModel):
    doctor = models.ForeignKey(
        "accounts.DoctorProfile", on_delete=models.CASCADE,
        related_name="prescription_templates",
    )
    name = models.CharField(max_length=120)
    medicine_name = models.CharField(max_length=150)
    dosage = models.CharField(max_length=100)
    frequency = models.CharField(max_length=100)
    duration_days = models.PositiveIntegerField(default=1)
    instructions = models.TextField(blank=True)

# from simple_history.models import HistoricalRecords
# inside each model:
# history = HistoricalRecords()