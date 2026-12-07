from rest_framework import serializers
from .models import AIModelConfig, AgentLog, HITLApproval


class AIModelConfigSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIModelConfig
        fields = ("id", "provider", "model_name", "is_default",
                  "temperature", "max_tokens", "created_at")
        read_only_fields = ("id", "created_at")


class AgentLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AgentLog
        fields = (
            "id", "user", "agent_name", "prompt", "response",
            "provider", "model_name", "tokens_used",
            "risk_level", "requires_approval", "approved", "approved_by",
            "created_at",
        )
        read_only_fields = (
            "id", "response", "tokens_used", "provider", "model_name",
            "approved", "approved_by", "created_at",
        )


class HITLApprovalSerializer(serializers.ModelSerializer):
    class Meta:
        model = HITLApproval
        fields = ("id", "agent_log", "action_type", "payload",
                  "reviewed", "reviewed_by", "decision_note", "created_at")
        read_only_fields = ("id", "created_at", "reviewed_by")


class ChatRequestSerializer(serializers.Serializer):
    message = serializers.CharField()
    agent = serializers.CharField(required=False, default="generic")


class PatientSummaryRequestSerializer(serializers.Serializer):
    patient_id = serializers.UUIDField()


class DrugInteractionRequestSerializer(serializers.Serializer):
    medicine_a = serializers.CharField()
    medicine_b = serializers.CharField()


class SuggestDiagnosisRequestSerializer(serializers.Serializer):
    encounter_id = serializers.UUIDField()
    symptoms = serializers.CharField()