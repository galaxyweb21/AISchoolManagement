from rest_framework import viewsets, permissions, status
from rest_framework.decorators import api_view, permission_classes, throttle_classes
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from django.shortcuts import get_object_or_404

from .models import AIModelConfig, AgentLog, HITLApproval
from .serializers import (
    AIModelConfigSerializer, AgentLogSerializer, HITLApprovalSerializer,
    ChatRequestSerializer, PatientSummaryRequestSerializer,
    DrugInteractionRequestSerializer, SuggestDiagnosisRequestSerializer,
)
from .agents import (
    summarize_patient_history, check_drug_interaction, suggest_diagnosis,
)
from .services import run_agent, AIRateLimitExceeded, AIProviderError
from patients.models import Patient
from clinical.models import Encounter, Diagnosis
from core.permissions import IsStaffRole


class AIModelConfigViewSet(viewsets.ModelViewSet):
    queryset = AIModelConfig.objects.all()
    serializer_class = AIModelConfigSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]


class AgentLogViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AgentLog.objects.all().order_by("-created_at")
    serializer_class = AgentLogSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["agent_name", "risk_level", "requires_approval", "approved"]


class HITLApprovalViewSet(viewsets.ModelViewSet):
    queryset = HITLApproval.objects.select_related("agent_log").all().order_by("-created_at")
    serializer_class = HITLApprovalSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["action_type", "reviewed"]

    def perform_update(self, serializer):
        inst = serializer.save(reviewed_by=self.request.user, reviewed=True)
        # Apply the approved action
        if inst.action_type == HITLApproval.ActionType.DIAGNOSIS and inst.reviewed:
            payload = inst.payload
            Diagnosis.objects.create(
                encounter_id=payload.get("encounter_id"),
                icd10_code=payload.get("icd10_code", ""),
                description=payload.get("description", ""),
                ai_suggested=True,
                approved_by_doctor=True,
            )


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated, IsStaffRole])
@throttle_classes([ScopedRateThrottle])
def ai_chat(request):
    s = ChatRequestSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    try:
        log = run_agent(
            s.validated_data["message"],
            user=request.user,
            agent_name=s.validated_data["agent"],
            risk="LOW",
        )
    except AIRateLimitExceeded as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
    except AIProviderError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"response": log.response, "log_id": str(log.id)})


ai_chat.cls.throttle_scope = "ai"


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated, IsStaffRole])
@throttle_classes([ScopedRateThrottle])
def patient_summary(request):
    s = PatientSummaryRequestSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    patient = get_object_or_404(Patient, id=s.validated_data["patient_id"])
    try:
        log = summarize_patient_history(patient, user=request.user)
    except AIRateLimitExceeded as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
    except AIProviderError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"summary": log.response, "log_id": str(log.id)})


patient_summary.cls.throttle_scope = "ai"


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated, IsStaffRole])
@throttle_classes([ScopedRateThrottle])
def drug_interaction(request):
    s = DrugInteractionRequestSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    try:
        log = check_drug_interaction(
            s.validated_data["medicine_a"],
            s.validated_data["medicine_b"],
            user=request.user,
        )
    except AIRateLimitExceeded as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
    except AIProviderError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)
    return Response({"interaction": log.response, "log_id": str(log.id)})


drug_interaction.cls.throttle_scope = "ai"


@api_view(["POST"])
@permission_classes([permissions.IsAuthenticated, IsStaffRole])
@throttle_classes([ScopedRateThrottle])
def suggest_dx(request):
    s = SuggestDiagnosisRequestSerializer(data=request.data)
    s.is_valid(raise_exception=True)
    encounter = get_object_or_404(Encounter, id=s.validated_data["encounter_id"])
    try:
        log = suggest_diagnosis(s.validated_data["symptoms"], user=request.user)
    except AIRateLimitExceeded as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_429_TOO_MANY_REQUESTS)
    except AIProviderError as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

    # Queue a HITL approval for the top suggestion
    HITLApproval.objects.create(
        agent_log=log,
        action_type=HITLApproval.ActionType.DIAGNOSIS,
        payload={
            "encounter_id": str(encounter.id),
            "raw_suggestions": log.response,
            "symptoms": s.validated_data["symptoms"],
        },
    )
    return Response({
        "suggestions": log.response,
        "log_id": str(log.id),
        "pending_approval": True,
    }, status=status.HTTP_202_ACCEPTED)


suggest_dx.cls.throttle_scope = "ai"