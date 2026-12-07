from django.contrib.auth.decorators import login_required
from django.db.models import Q

from patients.models import Patient
from appointments.models import Appointment
from clinical.models import Encounter

from django.http import HttpResponseForbidden
from django.shortcuts import render, get_object_or_404
from django.core.paginator import Paginator
from django.apps import apps


AUDITED_MODELS = {
    "patient":        ("patients",   "Patient"),
    "appointment":    ("appointments", "Appointment"),
    "encounter":      ("clinical",   "Encounter"),
    "diagnosis":      ("clinical",   "Diagnosis"),
    "prescription":   ("clinical",   "Prescription"),
    "vitalsign":      ("clinical",   "VitalSign"),
    "invoice":        ("billing",    "Invoice"),
    "payment":        ("billing",    "Payment"),
}


def _require_admin(user):
    return user.is_authenticated and user.role == "ADMIN"


@login_required
def audit_home(request):
    """Overview of every audited model with recent activity."""
    if not _require_admin(request.user):
        return HttpResponseForbidden("Admin only")

    summary = []
    for key, (app_label, model_name) in AUDITED_MODELS.items():
        model = apps.get_model(app_label, model_name)
        if not hasattr(model, "history"):
            continue
        hist = model.history.model
        latest = hist.objects.order_by("-history_date").first()
        summary.append({
            "key": key,
            "label": f"{model._meta.verbose_name.title()}",
            "count": hist.objects.count(),
            "last_change": latest.history_date if latest else None,
            "last_user": latest.history_user if latest else None,
        })

    return render(request, "core/audit_home.html", {"summary": summary})


@login_required
def audit_model(request, model_key):
    """List of every history row for one model, paginated."""
    if not _require_admin(request.user):
        return HttpResponseForbidden("Admin only")

    if model_key not in AUDITED_MODELS:
        return HttpResponseForbidden("Unknown model")

    app_label, model_name = AUDITED_MODELS[model_key]
    model = apps.get_model(app_label, model_name)
    if not hasattr(model, "history"):
        return HttpResponseForbidden("Model not audited")

    hist_model = model.history.model
    qs = hist_model.objects.select_related("history_user").order_by("-history_date")

    # Optional filters
    user_id = request.GET.get("user")
    action = request.GET.get("action")  # "+", "~", "-"
    if user_id:
        qs = qs.filter(history_user_id=user_id)
    if action:
        qs = qs.filter(history_type=action)

    paginator = Paginator(qs, 50)
    page = paginator.get_page(request.GET.get("page"))

    return render(request, "core/audit_model.html", {
        "model_key": model_key,
        "model_label": model._meta.verbose_name.title(),
        "page_obj": page,
        "action": action,
        "user_id": user_id,
    })


@login_required
def audit_record(request, model_key, record_id):
    """Timeline of changes for one specific record."""
    if not _require_admin(request.user):
        return HttpResponseForbidden("Admin only")

    if model_key not in AUDITED_MODELS:
        return HttpResponseForbidden("Unknown model")

    app_label, model_name = AUDITED_MODELS[model_key]
    model = apps.get_model(app_label, model_name)
    hist_model = model.history.model

    # Fetch the current record for a friendly header
    try:
        current = model.objects.get(pk=record_id)
    except model.DoesNotExist:
        current = None

    # Get every historical row for this record's primary key
    history = hist_model.objects.filter(id=record_id).select_related("history_user").order_by("-history_date")

    # Diff adjacent rows to show what changed
    rows = []
    prev = None
    for h in reversed(list(history)):  # oldest → newest
        changes = []
        if prev is not None:
            for field in model._meta.fields:
                fname = field.name
                old = getattr(prev, fname, None)
                new = getattr(h, fname, None)
                if old != new:
                    changes.append((field.verbose_name.title(), old, new))
        rows.append({"row": h, "changes": changes})
        prev = h

    rows.reverse()  # newest first

    return render(request, "core/audit_record.html", {
        "model_key": model_key,
        "model_label": model._meta.verbose_name.title(),
        "current": current,
        "rows": rows,
        "record_id": record_id,
    })


@login_required
def global_search(request):
    q = request.GET.get("q", "").strip()
    results = {"patients": [], "appointments": [], "encounters": []}
    if q:
        results["patients"] = Patient.objects.filter(
            Q(first_name__icontains=q) | Q(last_name__icontains=q) |
            Q(mrn__icontains=q) | Q(phone__icontains=q)
        )[:20]
        results["appointments"] = Appointment.objects.filter(
            Q(patient__first_name__icontains=q) | Q(patient__last_name__icontains=q) |
            Q(reason__icontains=q)
        ).select_related("patient", "doctor__user")[:20]
        results["encounters"] = Encounter.objects.filter(
            Q(patient__first_name__icontains=q) | Q(chief_complaint__icontains=q)
        ).select_related("patient", "doctor__user")[:20]
    return render(request, "core/search.html", {"q": q, "results": results})