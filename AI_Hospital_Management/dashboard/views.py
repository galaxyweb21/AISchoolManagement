from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone
from django.db.models import Count, Q
from datetime import timedelta

from patients.models import Patient
from appointments.models import Appointment
from clinical.models import Encounter, Prescription
from billing.models import Invoice
from pharmacy.models import Medicine, MedicineBatch
from laboratory.models import LabOrder
from ai_agent.models import AgentLog, HITLApproval
from django.db.models import Sum
from billing.models import Payment


@login_required
def home(request):
    user = request.user
    role = getattr(user, "role", "PATIENT")

    if role == "ADMIN":
        return _admin_dashboard(request)
    if role == "DOCTOR":
        return _doctor_dashboard(request, user)
    if role == "NURSE":
        return _nurse_dashboard(request)
    if role == "RECEPTIONIST":
        return _receptionist_dashboard(request)
    if role == "PHARMACIST":
        return _pharmacist_dashboard(request)
    return _patient_dashboard(request, user)


def _admin_dashboard(request):
    today = timezone.localdate()
    ctx = {
        "total_patients": Patient.objects.filter(is_active=True).count(),
        "total_appointments_today": Appointment.objects.filter(
            scheduled_at__date=today
        ).count(),
        "open_encounters": Encounter.objects.filter(closed_at__isnull=True).count(),
        "pending_invoices": Invoice.objects.exclude(status="PAID").count(),
        "low_stock": MedicineBatch.objects.filter(quantity__lt=20).count(),
        "pending_approvals": HITLApproval.objects.filter(reviewed=False).count(),
        "recent_ai_logs": AgentLog.objects.all()[:5],
        "recent_appointments": Appointment.objects.select_related(
            "patient", "doctor__user"
        ).order_by("-scheduled_at")[:8],
    }

    # ... inside _admin_dashboard:
    ctx.update({
        "revenue_this_month": Payment.objects.filter(
            created_at__year=timezone.now().year,
            created_at__month=timezone.now().month,
        ).aggregate(total=Sum("amount"))["total"] or 0,
        "appointments_by_status": Appointment.objects.values("status").annotate(n=Count("id")),
        "patients_by_gender": Patient.objects.values("gender").annotate(n=Count("id")),
    })
    return render(request, "dashboard/admin.html", ctx)


def _doctor_dashboard(request, user):
    today = timezone.localdate()
    doctor_profile = getattr(user, "doctor_profile", None)
    if doctor_profile is None:
        return render(request, "dashboard/no_profile.html", {"role": "Doctor"})

    qs = Appointment.objects.filter(doctor=doctor_profile).select_related("patient")
    ctx = {
        "today": qs.filter(scheduled_at__date=today).order_by("scheduled_at"),
        "upcoming": qs.filter(scheduled_at__gt=timezone.now()).order_by("scheduled_at")[:10],
        "recent_encounters": Encounter.objects.filter(
            doctor=doctor_profile
        ).select_related("patient").order_by("-started_at")[:8],
        "open_encounters": Encounter.objects.filter(
            doctor=doctor_profile, closed_at__isnull=True
        ).count(),
        "pending_approvals": HITLApproval.objects.filter(
            reviewed=False
        ).order_by("-created_at")[:5],
    }
    return render(request, "dashboard/doctor.html", ctx)


def _nurse_dashboard(request):
    today = timezone.localdate()
    ctx = {
        "checked_in_today": Appointment.objects.filter(
            scheduled_at__date=today, status="CHECKED_IN"
        ).select_related("patient", "doctor__user"),
        "waiting": Appointment.objects.filter(
            scheduled_at__date=today, status="SCHEDULED"
        ).count(),
        "pending_lab": LabOrder.objects.filter(status__in=["ORDERED", "COLLECTED"]).count(),
    }
    return render(request, "dashboard/nurse.html", ctx)


def _receptionist_dashboard(request):
    today = timezone.localdate()
    ctx = {
        "appointments_today": Appointment.objects.filter(
            scheduled_at__date=today
        ).select_related("patient", "doctor__user").order_by("scheduled_at"),
        "recent_patients": Patient.objects.order_by("-created_at")[:8],
        "unpaid_invoices": Invoice.objects.exclude(status="PAID").count(),
    }
    return render(request, "dashboard/receptionist.html", ctx)


def _pharmacist_dashboard(request):
    ctx = {
        "low_stock_batches": MedicineBatch.objects.filter(
            quantity__lt=20
        ).select_related("medicine")[:10],
        "total_medicines": Medicine.objects.count(),
        "expiring_soon": MedicineBatch.objects.filter(
            expiry_date__lte=timezone.localdate() + timedelta(days=90)
        ).select_related("medicine")[:10],
    }
    return render(request, "dashboard/pharmacist.html", ctx)


def _patient_dashboard(request, user):
    patient = getattr(user, "patient_record", None)
    if patient is None:
        return render(request, "dashboard/no_profile.html", {"role": "Patient"})

    ctx = {
        "patient": patient,
        "appointments": Appointment.objects.filter(patient=patient)
            .select_related("doctor__user").order_by("-scheduled_at")[:10],
        "encounters": Encounter.objects.filter(patient=patient)
            .select_related("doctor__user").order_by("-started_at")[:10],
        "invoices": Invoice.objects.filter(patient=patient)
            .order_by("-created_at")[:10],
    }
    return render(request, "dashboard/patient.html", ctx)