from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    AIModelConfigViewSet, AgentLogViewSet, HITLApprovalViewSet,
    ai_chat, patient_summary, drug_interaction, suggest_dx,
)
from . import html_views

app_name = "ai_agent"

router = DefaultRouter()
router.register("models", AIModelConfigViewSet, basename="ai-model")
router.register("logs", AgentLogViewSet, basename="agent-log")
router.register("approvals-api", HITLApprovalViewSet, basename="hitl-approval")

urlpatterns = [
    # HTML pages
    path("chat/", html_views.chat_page, name="chat"),
    path("approvals/", html_views.approvals_page, name="approvals"),
    path("approvals/<uuid:pk>/action/", html_views.approval_action, name="approval-action"),

    # JSON API endpoints
    path("chat-api/", ai_chat, name="ai-chat"),
    path("patient-summary/", patient_summary, name="ai-patient-summary"),
    path("drug-interaction/", drug_interaction, name="ai-drug-interaction"),
    path("suggest-diagnosis/", suggest_dx, name="ai-suggest-diagnosis"),
    path("patients/<uuid:patient_id>/summary/", html_views.patient_summary_page, name="patient_summary_page"),

    # DRF router (models, logs, approvals API)
    path("", include(router.urls)),
]