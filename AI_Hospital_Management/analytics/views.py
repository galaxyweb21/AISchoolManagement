from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.shortcuts import render

from core.pdf import render_pdf, pdf_response
from . import services


@login_required
def analytics_dashboard(request):
    if request.user.role not in ("ADMIN", "DOCTOR"):
        return HttpResponseForbidden("Not allowed")

    days = int(request.GET.get("days", 30))
    start, end = services.default_range(days)

    context = {
        "days": days,
        "start": start,
        "end": end,

        # Appointments
        "appointments_per_day": services.appointments_per_day(start, end),
        "appointments_by_status": services.appointments_by_status(start, end),
        "appointments_by_hour": services.appointments_by_hour(),
        "appointments_by_weekday": services.appointments_by_weekday(),

        # Revenue
        "revenue_per_day": services.revenue_per_day(start, end),
        "revenue_by_method": services.revenue_by_method(start, end),
        "outstanding_balance": services.outstanding_balance(),

        # Patients
        "patients_by_gender": services.patients_by_gender(),
        "patients_by_age_group": services.patients_by_age_group(),

        # Doctors
        "doctor_productivity": services.doctor_productivity(start, end, limit=8),

        # Lab / Pharmacy
        "lab_orders_by_status": services.lab_orders_by_status(),
        "low_stock_count": services.low_stock_count(),
        "expiring_soon_count": services.expiring_soon_count(),

        # AI
        "ai_usage": services.ai_usage_summary(start, end),
    }
    return render(request, "analytics/dashboard.html", context)


@login_required
def analytics_pdf(request):
    if request.user.role not in ("ADMIN", "DOCTOR"):
        return HttpResponseForbidden("Not allowed")

    days = int(request.GET.get("days", 30))
    start, end = services.default_range(days)

    context = {
        "days": days,
        "start": start,
        "end": end,
        "appointments_by_status": services.appointments_by_status(start, end),
        "revenue_by_method": services.revenue_by_method(start, end),
        "patients_by_gender": services.patients_by_gender(),
        "patients_by_age_group": services.patients_by_age_group(),
        "doctor_productivity": services.doctor_productivity(start, end, limit=20),
        "outstanding_balance": services.outstanding_balance(),
        "low_stock_count": services.low_stock_count(),
        "expiring_soon_count": services.expiring_soon_count(),
        "ai_usage": services.ai_usage_summary(start, end),
    }
    pdf = render_pdf("pdf/analytics_summary.html", context)
    return pdf_response(pdf, f"analytics-{start}-to-{end}.pdf")