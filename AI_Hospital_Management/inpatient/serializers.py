from rest_framework import serializers
from .models import Ward, Bed, Admission, BedTransfer, DischargeSummary


class WardSerializer(serializers.ModelSerializer):
    bed_count = serializers.IntegerField(read_only=True)
    available_bed_count = serializers.IntegerField(read_only=True)
    occupancy_rate = serializers.FloatField(read_only=True)

    class Meta:
        model = Ward
        fields = [
            "id", "name", "ward_type", "floor", "is_active",
            "bed_count", "available_bed_count", "occupancy_rate",
        ]


class BedSerializer(serializers.ModelSerializer):
    ward_name = serializers.CharField(source="ward.name", read_only=True)

    class Meta:
        model = Bed
        fields = ["id", "ward", "ward_name", "bed_number", "bed_type", "status", "daily_rate"]


class AdmissionSerializer(serializers.ModelSerializer):
    patient_name = serializers.CharField(source="patient.full_name", read_only=True)
    bed_label = serializers.CharField(source="bed.__str__", read_only=True)
    length_of_stay_days = serializers.IntegerField(read_only=True)

    class Meta:
        model = Admission
        fields = [
            "id", "patient", "patient_name", "encounter", "bed", "bed_label",
            "admitting_doctor", "admission_type", "reason", "status",
            "admitted_at", "expected_discharge_date", "discharged_at",
            "length_of_stay_days",
        ]
        read_only_fields = ["discharged_at"]

    def validate_bed(self, bed):
        if self.instance is None and bed.status != Bed.Status.AVAILABLE:
            raise serializers.ValidationError(f"Bed {bed} is not available for admission.")
        return bed


class BedTransferSerializer(serializers.ModelSerializer):
    class Meta:
        model = BedTransfer
        fields = ["id", "admission", "from_bed", "to_bed", "reason", "transferred_by", "transferred_at"]
        read_only_fields = ["transferred_by", "transferred_at"]


class DischargeSummarySerializer(serializers.ModelSerializer):
    class Meta:
        model = DischargeSummary
        fields = [
            "id", "admission", "diagnosis_summary", "treatment_summary",
            "condition_on_discharge", "discharge_medications",
            "follow_up_instructions", "ai_generated_draft", "prepared_by",
        ]
        read_only_fields = ["prepared_by"]
