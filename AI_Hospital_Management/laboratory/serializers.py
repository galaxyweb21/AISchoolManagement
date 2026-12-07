from rest_framework import serializers
from .models import LabTest, LabOrder, LabResult


class LabTestSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabTest
        fields = ("id", "name", "code", "price", "sample_type", "created_at")
        read_only_fields = ("id", "created_at")


class LabResultSerializer(serializers.ModelSerializer):
    class Meta:
        model = LabResult
        fields = ("id", "order", "result_value", "reference_range",
                  "is_abnormal", "ai_summary", "document",
                  "reported_by", "reported_at")
        read_only_fields = ("id", "reported_at", "ai_summary")


class LabOrderSerializer(serializers.ModelSerializer):
    result = LabResultSerializer(read_only=True)

    class Meta:
        model = LabOrder
        fields = ("id", "encounter", "test", "ordered_by", "status",
                  "ordered_at", "result")
        read_only_fields = ("id", "ordered_at")