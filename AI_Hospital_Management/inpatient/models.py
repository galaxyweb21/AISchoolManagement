from django.core.exceptions import ValidationError
from django.db import models
from django.utils import timezone
from core.models import TimeStampedModel
from simple_history.models import HistoricalRecords


class Ward(TimeStampedModel):
    class WardType(models.TextChoices):
        GENERAL = "GENERAL", "General"
        ICU = "ICU", "Intensive Care"
        NICU = "NICU", "Neonatal ICU"
        MATERNITY = "MATERNITY", "Maternity"
        SURGICAL = "SURGICAL", "Surgical"
        PEDIATRIC = "PEDIATRIC", "Pediatric"
        ISOLATION = "ISOLATION", "Isolation"

    name = models.CharField(max_length=120, unique=True)
    ward_type = models.CharField(max_length=20, choices=WardType.choices, default=WardType.GENERAL)
    floor = models.CharField(max_length=20, blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.get_ward_type_display()})"

    @property
    def bed_count(self):
        return self.beds.count()

    @property
    def available_bed_count(self):
        return self.beds.filter(status=Bed.Status.AVAILABLE).count()

    @property
    def occupancy_rate(self):
        total = self.bed_count
        if not total:
            return 0
        occupied = self.beds.filter(status=Bed.Status.OCCUPIED).count()
        return round((occupied / total) * 100, 1)


class Bed(TimeStampedModel):
    class Status(models.TextChoices):
        AVAILABLE = "AVAILABLE", "Available"
        OCCUPIED = "OCCUPIED", "Occupied"
        RESERVED = "RESERVED", "Reserved"
        MAINTENANCE = "MAINTENANCE", "Under Maintenance"
        CLEANING = "CLEANING", "Cleaning / Turnover"

    class BedType(models.TextChoices):
        STANDARD = "STANDARD", "Standard"
        ICU = "ICU", "ICU"
        VENTILATOR = "VENTILATOR", "Ventilator"
        ISOLATION = "ISOLATION", "Isolation"

    ward = models.ForeignKey(Ward, on_delete=models.CASCADE, related_name="beds")
    bed_number = models.CharField(max_length=20)
    bed_type = models.CharField(max_length=20, choices=BedType.choices, default=BedType.STANDARD)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.AVAILABLE)
    daily_rate = models.DecimalField(max_digits=10, decimal_places=2, default=0)

    history = HistoricalRecords()

    class Meta:
        ordering = ["ward__name", "bed_number"]
        constraints = [
            models.UniqueConstraint(fields=["ward", "bed_number"], name="unique_bed_per_ward"),
        ]

    def __str__(self):
        return f"{self.ward.name} / Bed {self.bed_number} ({self.get_status_display()})"


class Admission(TimeStampedModel):
    class Status(models.TextChoices):
        ADMITTED = "ADMITTED", "Admitted"
        DISCHARGED = "DISCHARGED", "Discharged"
        TRANSFERRED_OUT = "TRANSFERRED_OUT", "Transferred to Another Facility"
        DECEASED = "DECEASED", "Deceased"
        LAMA = "LAMA", "Left Against Medical Advice"

    class AdmissionType(models.TextChoices):
        EMERGENCY = "EMERGENCY", "Emergency"
        ELECTIVE = "ELECTIVE", "Elective"
        TRANSFER_IN = "TRANSFER_IN", "Transfer From Another Facility"

    patient = models.ForeignKey("patients.Patient", on_delete=models.CASCADE, related_name="admissions")
    encounter = models.ForeignKey(
        "clinical.Encounter", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="admissions",
    )
    bed = models.ForeignKey(Bed, on_delete=models.PROTECT, related_name="admissions")
    admitting_doctor = models.ForeignKey(
        "accounts.DoctorProfile", on_delete=models.SET_NULL, null=True, related_name="admissions"
    )
    admission_type = models.CharField(max_length=20, choices=AdmissionType.choices, default=AdmissionType.ELECTIVE)
    reason = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ADMITTED)
    admitted_at = models.DateTimeField(default=timezone.now)
    expected_discharge_date = models.DateField(null=True, blank=True)
    discharged_at = models.DateTimeField(null=True, blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["-admitted_at"]

    def __str__(self):
        return f"{self.patient.full_name} — {self.bed} ({self.get_status_display()})"

    def clean(self):
        if self.status == self.Status.ADMITTED and self.bed_id:
            conflict = (
                Admission.objects.filter(bed=self.bed, status=self.Status.ADMITTED)
                .exclude(pk=self.pk)
                .exists()
            )
            if conflict:
                raise ValidationError(f"Bed {self.bed} is already occupied by another active admission.")

    def save(self, *args, **kwargs):
        creating = self.pk is None
        self.full_clean(exclude=None, validate_unique=False)
        super().save(*args, **kwargs)
        if creating and self.status == self.Status.ADMITTED:
            self.bed.status = Bed.Status.OCCUPIED
            self.bed.save(update_fields=["status"])

    @property
    def length_of_stay_days(self):
        end = self.discharged_at or timezone.now()
        return max((end - self.admitted_at).days, 0)

    @property
    def is_active(self):
        return self.status == self.Status.ADMITTED

    def discharge(self, status=Status.DISCHARGED, when=None):
        """Free up the bed and close the admission."""
        self.status = status
        self.discharged_at = when or timezone.now()
        self.save(update_fields=["status", "discharged_at", "updated_at"])
        self.bed.status = Bed.Status.CLEANING
        self.bed.save(update_fields=["status"])


class BedTransfer(TimeStampedModel):
    admission = models.ForeignKey(Admission, on_delete=models.CASCADE, related_name="transfers")
    from_bed = models.ForeignKey(Bed, on_delete=models.SET_NULL, null=True, related_name="transfers_from")
    to_bed = models.ForeignKey(Bed, on_delete=models.SET_NULL, null=True, related_name="transfers_to")
    reason = models.TextField(blank=True)
    transferred_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)
    transferred_at = models.DateTimeField(default=timezone.now)

    class Meta:
        ordering = ["-transferred_at"]

    def __str__(self):
        return f"{self.admission.patient.full_name}: {self.from_bed} → {self.to_bed}"


class DischargeSummary(TimeStampedModel):
    admission = models.OneToOneField(Admission, on_delete=models.CASCADE, related_name="discharge_summary")
    diagnosis_summary = models.TextField(blank=True)
    treatment_summary = models.TextField(blank=True)
    condition_on_discharge = models.CharField(max_length=120, blank=True)
    discharge_medications = models.TextField(blank=True)
    follow_up_instructions = models.TextField(blank=True)
    ai_generated_draft = models.BooleanField(default=False)
    prepared_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)

    history = HistoricalRecords()

    def __str__(self):
        return f"Discharge summary — {self.admission.patient.full_name}"
