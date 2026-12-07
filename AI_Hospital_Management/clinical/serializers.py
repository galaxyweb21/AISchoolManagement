from rest_framework import serializers
from .models import Encounter, Diagnosis, Prescription, VitalSign


class DiagnosisSerializer(serializers.ModelSerializer):
    class Meta:
        model = Diagnosis
        fields = ("id", "encounter", "icd10_code", "description",
                  "is_primary", "ai_suggested", "approved_by_doctor", "created_at")
        read_only_fields = ("id", "created_at")


class PrescriptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = Prescription
        fields = ("id", "encounter", "medicine_name", "dosage", "frequency",
                  "duration_days", "instructions", "ai_flagged_interaction",
                  "approved_by_doctor", "created_at")
        read_only_fields = ("id", "created_at")


class VitalSignSerializer(serializers.ModelSerializer):
    class Meta:
        model = VitalSign
        fields = ("id", "encounter", "temperature_c", "heart_rate",
                  "blood_pressure", "respiratory_rate", "oxygen_saturation",
                  "recorded_by", "created_at")
        read_only_fields = ("id", "created_at")


class EncounterSerializer(serializers.ModelSerializer):
    diagnoses = DiagnosisSerializer(many=True, read_only=True)
    prescriptions = PrescriptionSerializer(many=True, read_only=True)
    vitals = VitalSignSerializer(many=True, read_only=True)

    class Meta:
        model = Encounter
        fields = (
            "id", "patient", "doctor", "appointment", "encounter_type",
            "chief_complaint", "notes", "started_at", "closed_at",
            "diagnoses", "prescriptions", "vitals",
        )
        read_only_fields = ("id", "started_at")