from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from .models import AgentLog, HITLApproval
from patients.models import Patient
from .agents import summarize_patient_history
from .services import AIRateLimitExceeded, AIProviderError


@login_required
def chat_page(request):
    logs = AgentLog.objects.filter(user=request.user).order_by("-created_at")[:20]
    return render(request, "ai_agent/chat.html", {"logs": logs})


@login_required
def approvals_page(request):
    approvals = HITLApproval.objects.filter(reviewed=False).order_by("-created_at")
    return render(request, "ai_agent/approvals.html", {"approvals": approvals})


@require_POST
@login_required
def approval_action(request, pk):
    approval = get_object_or_404(HITLApproval, pk=pk)

    if "reject" in request.POST:
        approval.reviewed = True
        approval.reviewed_by = request.user
        approval.decision_note = "Rejected by " + request.user.username
        approval.save()
        messages.warning(request, "Approval rejected.")
    else:
        approval.reviewed = True
        approval.reviewed_by = request.user
        approval.decision_note = "Approved by " + request.user.username
        approval.save()

        # Apply the approved action (e.g. create the Diagnosis)
        from clinical.models import Diagnosis
        if approval.action_type == HITLApproval.ActionType.DIAGNOSIS:
            payload = approval.payload or {}
            encounter_id = payload.get("encounter_id")
            if encounter_id:
                Diagnosis.objects.create(
                    encounter_id=encounter_id,
                    icd10_code=payload.get("icd10_code", ""),
                    description=payload.get("description", "") or payload.get("raw_suggestions", "")[:200],
                    ai_suggested=True,
                    approved_by_doctor=True,
                )
        messages.success(request, "Approval applied.")

    return redirect("ai_agent:approvals")


@login_required
def patient_summary_page(request, patient_id):
    patient = get_object_or_404(Patient, pk=patient_id)
    summary = None
    if request.method == "POST":
        try:
            log = summarize_patient_history(patient, user=request.user)
            summary = log.response
        except AIRateLimitExceeded as exc:
            messages.warning(request, str(exc))
        except AIProviderError as exc:
            messages.error(request, f"AI assistant is temporarily unavailable: {exc}")
    return render(request, "ai_agent/patient_summary.html", {
        "patient": patient,
        "summary": summary,
    })