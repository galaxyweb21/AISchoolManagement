from rest_framework import serializers
from .models import Patient, EmergencyContact


class EmergencyContactSerializer(serializers.ModelSerializer):
    class Meta:
        model = EmergencyContact
        fields = ("id", "name", "relationship", "phone", "created_at")
        read_only_fields = ("id", "created_at")


class PatientSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(read_only=True)
    emergency_contacts = EmergencyContactSerializer(many=True, read_only=True)

    class Meta:
        model = Patient
        fields = (
            "id", "mrn", "user", "first_name", "last_name", "full_name",
            "date_of_birth", "gender", "national_id", "phone", "email",
            "address", "blood_group", "allergies", "chronic_conditions",
            "is_active", "emergency_contacts", "created_at", "updated_at",
        )
        read_only_fields = ("id", "mrn", "created_at", "updated_at")