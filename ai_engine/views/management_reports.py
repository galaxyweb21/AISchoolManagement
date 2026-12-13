from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from ai_engine.models import ScheduledSchoolReport, SchoolManagementReportRun
from ai_engine.services.management_reporting import ManagementReportingService


def _authorized_context(request):
    school = getattr(request.user, "school", None)
    if not school or not ManagementReportingService.can_access(request.user):
        return None
    return school


@login_required
@require_GET
def management_reports(request):
    school = _authorized_context(request)
    if not school:
        return HttpResponseForbidden("You do not have permission to access school-wide management reports.")

    try:
        snapshot = ManagementReportingService.build_snapshot(school, request.user)
    except Exception:
        snapshot = None
        messages.warning(request, "The report preview is temporarily unavailable. Check source data and permissions.")

    schedules = ScheduledSchoolReport.objects.filter(
        school=school, created_by=request.user
    ).order_by("next_run_at")
    runs = SchoolManagementReportRun.objects.filter(
        school=school, requested_by=request.user
    ).order_by("-generated_at")[:10]
    return render(request, "ai_engine/management_reports.html", {
        "snapshot": snapshot,
        "schedules": schedules,
        "report_runs": runs,
        "today": timezone.localdate(),
    })


@login_required
@require_POST
def create_management_report_schedule(request):
    school = _authorized_context(request)
    if not school:
        return HttpResponseForbidden("Permission denied.")

    if not (getattr(request.user, "email", "") or "").strip():
        messages.error(request, "Add an email address to your account before scheduling report delivery.")
        return redirect("ai_engine:management_reports")

    cadence = (request.POST.get("cadence") or "").upper()
    try:
        if cadence == "WEEKLY":
            weekday = int(request.POST.get("weekday", "0"))
            if weekday < 0 or weekday > 6:
                raise ValueError
            month_day = 1
        elif cadence == "MONTHLY":
            month_day = int(request.POST.get("month_day", "1"))
            if month_day < 1 or month_day > 28:
                raise ValueError
            weekday = 0
        else:
            raise ValueError
        next_run = ManagementReportingService.next_run(
            cadence, weekday=weekday, month_day=month_day
        )
    except (TypeError, ValueError):
        messages.error(request, "Choose a valid weekly day or a monthly day between 1 and 28.")
        return redirect("ai_engine:management_reports")

    ScheduledSchoolReport.objects.create(
        school=school,
        created_by=request.user,
        cadence=cadence,
        weekday=weekday,
        month_day=month_day,
        next_run_at=next_run,
        is_active=True,
    )
    messages.success(request, "Your scheduled management report has been created. It will be emailed to your account address.")
    return redirect("ai_engine:management_reports")


@login_required
@require_POST
def toggle_management_report_schedule(request, schedule_id):
    school = _authorized_context(request)
    if not school:
        return HttpResponseForbidden("Permission denied.")
    schedule = get_object_or_404(
        ScheduledSchoolReport,
        pk=schedule_id,
        school=school,
        created_by=request.user,
    )
    schedule.is_active = not schedule.is_active
    schedule.save(update_fields=["is_active", "updated_at"])
    messages.success(
        request,
        "Scheduled report {}.".format("resumed" if schedule.is_active else "paused"),
    )
    return redirect("ai_engine:management_reports")


@login_required
@require_GET
def export_management_report_pdf(request):
    school = _authorized_context(request)
    if not school:
        return HttpResponseForbidden("Permission denied.")
    try:
        snapshot = ManagementReportingService.build_snapshot(school, request.user)
        content = ManagementReportingService.render_pdf(snapshot)
    except PermissionError:
        return HttpResponseForbidden("Permission denied.")
    except Exception:
        return HttpResponse("The management report could not be generated from the available records.", status=503)
    response = HttpResponse(content, content_type="application/pdf")
    response["Content-Disposition"] = 'attachment; filename="school-management-report-{}.pdf"'.format(
        timezone.localdate().isoformat()
    )
    return response


@login_required
@require_GET
def export_management_report_csv(request):
    school = _authorized_context(request)
    if not school:
        return HttpResponseForbidden("Permission denied.")
    try:
        snapshot = ManagementReportingService.build_snapshot(school, request.user)
        content = ManagementReportingService.render_csv(snapshot)
    except PermissionError:
        return HttpResponseForbidden("Permission denied.")
    except Exception:
        return HttpResponse("The management report could not be generated from the available records.", status=503)
    response = HttpResponse(content, content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="school-management-report-{}.csv"'.format(
        timezone.localdate().isoformat()
    )
    return response
