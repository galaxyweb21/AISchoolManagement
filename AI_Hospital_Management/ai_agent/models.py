from django.db import models
from core.models import TimeStampedModel


class AIModelConfig(TimeStampedModel):
    class Provider(models.TextChoices):
        OPENAI = "openai", "OpenAI"
        ANTHROPIC = "anthropic", "Anthropic"
        GROQ = "groq", "Groq"
        LOCAL = "local", "Local"

    provider = models.CharField(max_length=20, choices=Provider.choices, default=Provider.OPENAI)
    model_name = models.CharField(max_length=80, default="gpt-4o-mini")
    is_default = models.BooleanField(default=False)
    temperature = models.FloatField(default=0.2)
    max_tokens = models.PositiveIntegerField(default=1024)


class AgentLog(TimeStampedModel):
    class Risk(models.TextChoices):
        LOW = "LOW", "Low"
        MEDIUM = "MEDIUM", "Medium"
        HIGH = "HIGH", "High"

    user = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True)
    agent_name = models.CharField(max_length=80)
    prompt = models.TextField()
    response = models.TextField(blank=True)
    provider = models.CharField(max_length=20, blank=True)
    model_name = models.CharField(max_length=80, blank=True)
    tokens_used = models.PositiveIntegerField(default=0)
    risk_level = models.CharField(max_length=6, choices=Risk.choices, default=Risk.LOW)
    requires_approval = models.BooleanField(default=False)
    approved = models.BooleanField(default=False)
    approved_by = models.ForeignKey(
        "accounts.User", on_delete=models.SET_NULL, null=True, blank=True,
        related_name="approved_ai_logs",
    )


class HITLApproval(TimeStampedModel):
    """Human-in-the-loop queue for AI-suggested clinical actions."""
    class ActionType(models.TextChoices):
        DIAGNOSIS = "DIAGNOSIS", "AI-Suggested Diagnosis"
        PRESCRIPTION = "PRESCRIPTION", "AI-Suggested Prescription"
        APPOINTMENT = "APPOINTMENT", "AI-Booked Appointment"

    agent_log = models.ForeignKey(AgentLog, on_delete=models.CASCADE, related_name="approvals")
    action_type = models.CharField(max_length=20, choices=ActionType.choices)
    payload = models.JSONField(default=dict)
    reviewed = models.BooleanField(default=False)
    reviewed_by = models.ForeignKey("accounts.User", on_delete=models.SET_NULL, null=True, blank=True)
    decision_note = models.TextField(blank=True)