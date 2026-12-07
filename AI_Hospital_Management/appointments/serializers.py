from rest_framework import serializers
from .models import Availability, Appointment, Triage


class AvailabilitySerializer(serializers.ModelSerializer):
    class Meta:
        model = Availability
        fields = ("id", "doctor", "weekday", "start_time", "end_time",
                  "slot_minutes", "created_at")
        read_only_fields = ("id", "created_at")


class AppointmentSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.full_name", read_only=True)
    doctor_name = serializers.CharField(source="doctor.user.get_full_name", read_only=True)

    class Meta:
        model = Appointment
        fields = (
            "id", "patient", "patient_name", "doctor", "doctor_name",
            "scheduled_at", "duration_minutes", "status", "reason", "notes",
            "created_at", "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")


class TriageSerializer(serializers.ModelSerializer):
    # Override fields to make them optional for the API
    acuity = serializers.IntegerField(required=False, allow_null=True)
    symptoms = serializers.CharField(required=False, allow_blank=True)
    structured_symptoms = serializers.JSONField(required=False)
    vitals = serializers.JSONField(required=False)

    class Meta:
        model = Triage
        fields = ("id", "appointment", "acuity", "symptoms", "structured_symptoms", "vitals", "created_at")
        read_only_fields = ("id", "created_at")