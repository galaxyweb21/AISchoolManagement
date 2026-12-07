from rest_framework import serializers
from .models import Medicine, MedicineBatch, Dispense, StockLog


class MedicineBatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = MedicineBatch
        fields = ("id", "medicine", "batch_number", "expiry_date", "quantity", "created_at")
        read_only_fields = ("id", "created_at")


class MedicineSerializer(serializers.ModelSerializer):
    batches = MedicineBatchSerializer(many=True, read_only=True)

    class Meta:
        model = Medicine
        fields = ("id", "name", "generic_name", "category", "unit",
                  "unit_price", "reorder_level", "batches", "created_at")
        read_only_fields = ("id", "created_at")


class DispenseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dispense
        fields = ("id", "prescription", "batch", "quantity",
                  "dispensed_by", "dispensed_at")
        read_only_fields = ("id", "dispensed_at")


class StockLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = StockLog
        fields = ("id", "batch", "change", "reason", "note", "created_at")
        read_only_fields = ("id", "created_at")