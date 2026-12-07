from django.db import models
from core.models import TimeStampedModel
from simple_history.models import HistoricalRecords


class Availability(TimeStampedModel):
    class Weekday(models.IntegerChoices):
        MON = 0, "Monday"
        TUE = 1, "Tuesday"
        WED = 2, "Wednesday"
        THU = 3, "Thursday"
        FRI = 4, "Friday"
        SAT = 5, "Saturday"
        SUN = 6, "Sunday"

    doctor = models.ForeignKey(
        "accounts.DoctorProfile", on_delete=models.CASCADE, related_name="availabilities"
    )
    weekday = models.IntegerField(choices=Weekday.choices)
    start_time = models.TimeField()
    end_time = models.TimeField()
    slot_minutes = models.PositiveIntegerField(default=30)


class Appointment(TimeStampedModel):
    class Status(models.TextChoices):
        SCHEDULED = "SCHEDULED", "Scheduled"
        CHECKED_IN = "CHECKED_IN", "Checked In"
        IN_PROGRESS = "IN_PROGRESS", "In Progress"
        COMPLETED = "COMPLETED", "Completed"
        CANCELLED = "CANCELLED", "Cancelled"
        NO_SHOW = "NO_SHOW", "No Show"

    patient = models.ForeignKey("patients.Patient", on_delete=models.CASCADE, related_name="appointments")
    doctor = models.ForeignKey("accounts.DoctorProfile", on_delete=models.CASCADE, related_name="appointments")
    scheduled_at = models.DateTimeField()
    duration_minutes = models.PositiveIntegerField(default=30)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.SCHEDULED)
    reason = models.TextField(blank=True)
    notes = models.TextField(blank=True)

    history = HistoricalRecords()

    class Meta:
        ordering = ["-scheduled_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["doctor", "scheduled_at"],
                name="unique_doctor_slot",
            )
        ]

    def has_conflict(self):
        from datetime import timedelta
        end = self.scheduled_at + timedelta(minutes=self.duration_minutes)
        overlapping = Appointment.objects.filter(
            doctor=self.doctor,
            scheduled_at__lt=end,
            scheduled_at__gte=self.scheduled_at - timedelta(minutes=120),
            status__in=[self.Status.SCHEDULED, self.Status.CHECKED_IN, self.Status.IN_PROGRESS],
        ).exclude(pk=self.pk)
        for other in overlapping:
            other_end = other.scheduled_at + timedelta(minutes=other.duration_minutes)
            if other.scheduled_at < end and other_end > self.scheduled_at:
                return other
        return None

    def __str__(self):
        return f"{self.patient.full_name} → Dr. {self.doctor.user.last_name} @ {self.scheduled_at}"


class Triage(TimeStampedModel):
    class Acuity(models.IntegerChoices):
        LEVEL_1 = 1, "Resuscitation"
        LEVEL_2 = 2, "Emergent"
        LEVEL_3 = 3, "Urgent"
        LEVEL_4 = 4, "Less Urgent"
        LEVEL_5 = 5, "Non-Urgent"

    appointment = models.OneToOneField("appointments.Appointment", on_delete=models.CASCADE, related_name="triage")

    acuity = models.IntegerField(choices=Acuity.choices, null=True, blank=True)
    symptoms = models.TextField(blank=True)
    structured_symptoms = models.JSONField(default=dict, blank=True)
    vitals = models.JSONField(default=dict, blank=True)

