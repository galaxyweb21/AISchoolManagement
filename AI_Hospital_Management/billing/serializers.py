from rest_framework import serializers
from .models import Invoice, InvoiceItem, Payment, InsuranceClaim


class InvoiceItemSerializer(serializers.ModelSerializer):
    subtotal = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = InvoiceItem
        fields = ("id", "invoice", "service_code", "description",
                  "quantity", "unit_price", "subtotal")
        read_only_fields = ("id", "subtotal")


class PaymentSerializer(serializers.ModelSerializer):
    class Meta:
        model = Payment
        fields = ("id", "invoice", "amount", "method", "reference", "created_at")
        read_only_fields = ("id", "created_at")


class InsuranceClaimSerializer(serializers.ModelSerializer):
    class Meta:
        model = InsuranceClaim
        fields = ("id", "invoice", "provider", "policy_number",
                  "claim_amount", "status", "response_date", "created_at")
        read_only_fields = ("id", "created_at")


class InvoiceSerializer(serializers.ModelSerializer):
    items = InvoiceItemSerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)
    balance = serializers.DecimalField(max_digits=12, decimal_places=2, read_only=True)

    class Meta:
        model = Invoice
        fields = ("id", "patient", "encounter", "total_amount", "amount_paid",
                  "status", "balance", "items", "payments",
                  "created_at", "updated_at")
        read_only_fields = ("id", "balance", "created_at", "updated_at")