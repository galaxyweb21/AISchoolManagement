from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_GET, require_POST

from ai_engine.models import (
    SchoolImprovementPlan,
    SchoolImprovementProgress,
    SchoolImprovementMilestone,
    SchoolManagementAction,
    SchoolManagementActionUpdate,
)
from ai_engine.services.school_improvement_planner import SchoolImprovementPlannerService
from ai_engine.services.school_improvement_execution import SchoolImprovementExecutionService


def _planner_context(request):
    school = getattr(request.user, "school", None)
    if not school or not SchoolImprovementPlannerService.can_access(request.user):
        return None, [], []
    domains = SchoolImprovementPlannerService.allowed_domains(request.user)
    from ai_engine.views.management_actions import _can_manage
    manageable = [
        domain for domain in domains if _can_manage(request.user, domain, domains)
    ]
    return school, domains, manageable


def _plan_for_user(request, plan_id, school, domains):
    return get_object_or_404(
        SchoolImprovementPlan.objects.select_related(
            "owner", "created_by", "approved_by", "management_action"
        ),
        pk=plan_id,
        school=school,
        domain__in=domains,
    )


@login_required
@require_GET
def school_improvement_planner(request):
    school, domains, manageable = _planner_context(request)
    if not school:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("You do not have permission to access school improvement plans.")

    plans = (
        SchoolImprovementPlan.objects.filter(school=school, domain__in=domains)
        .select_related("owner", "created_by", "approved_by", "management_action")
        .prefetch_related("progress_entries", "milestones")
        .order_by("-updated_at")
    )
    execution_data = SchoolImprovementExecutionService.build_dashboard(
        plans, today=timezone.localdate()
    )
    plan_rows = []
    for row in execution_data["rows"]:
        plan = row["plan"]
        progress_items = list(plan.progress_entries.all())
        latest = progress_items[0] if progress_items else None
        plan_rows.append({
            "plan": plan,
            "latest_progress": latest,
            "execution": row["execution"],
        })

    try:
        suggestion_data = SchoolImprovementPlannerService.build_suggestions(
            school, request.user
        )
        suggestions = [
            item for item in suggestion_data["suggestions"]
            if item["domain"] in manageable
        ]
        methodology = suggestion_data["methodology"]
    except Exception:
        suggestions, methodology = [], (
            "Benchmark suggestions are temporarily unavailable. Existing plans remain accessible."
        )

    plan_summary = dict(execution_data["summary"])
    plan_summary.update({
        "total": len(plan_rows),
        "draft": sum(1 for row in plan_rows if row["plan"].status == "DRAFT"),
    })
    User = get_user_model()
    eligible_assignees = User.objects.filter(
        school=school, is_active=True
    ).exclude(role__in=("STUDENT", "PARENT")).order_by("first_name", "last_name", "username")

    return render(request, "ai_engine/school_improvement_planner.html", {
        "plan_rows": plan_rows,
        "plan_summary": plan_summary,
        "eligible_assignees": eligible_assignees,
        "suggestions": suggestions,
        "methodology": methodology,
        "manageable_domains": [
            item for item in SchoolImprovementPlan.DOMAIN_CHOICES
            if item[0] in manageable
        ],
        "today": timezone.localdate(),
        "status_choices": SchoolImprovementPlan.STATUS_CHOICES,
        "can_create": bool(manageable),
    })


@login_required
@require_POST
def create_school_improvement_plan(request):
    school, domains, manageable = _planner_context(request)
    if not school:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Permission denied.")

    domain = (request.POST.get("domain") or "").strip().lower()
    if domain not in manageable:
        messages.error(request, "You are not authorized to create a plan in that area.")
        return redirect("ai_engine:school_improvement_planner")

    title = (request.POST.get("title") or "").strip()
    problem = (request.POST.get("problem_statement") or "").strip()
    objective = (request.POST.get("objective") or "").strip()
    success_measure = (request.POST.get("success_measure") or "").strip()
    if not title or not problem or not objective or not success_measure:
        messages.error(request, "Complete the title, problem, objective and success measure.")
        return redirect("ai_engine:school_improvement_planner")

    start_raw = (request.POST.get("start_date") or "").strip()
    target_raw = (request.POST.get("target_date") or "").strip()
    review_raw = (request.POST.get("review_date") or "").strip()
    start_date = parse_date(start_raw) if start_raw else timezone.localdate()
    target_date = parse_date(target_raw) if target_raw else None
    review_date = parse_date(review_raw) if review_raw else None
    if not start_date or (target_raw and not target_date) or (review_raw and not review_date):
        messages.error(request, "Enter valid start, target and review dates.")
        return redirect("ai_engine:school_improvement_planner")
    priority = (request.POST.get("priority") or "MEDIUM").upper()
    if priority not in dict(SchoolImprovementPlan.PRIORITY_CHOICES):
        messages.error(request, "Choose a valid plan priority.")
        return redirect("ai_engine:school_improvement_planner")
    if target_date and target_date < start_date:
        messages.error(request, "The target date cannot be earlier than the start date.")
        return redirect("ai_engine:school_improvement_planner")
    if review_date and review_date < start_date:
        messages.error(request, "The review date cannot be earlier than the start date.")
        return redirect("ai_engine:school_improvement_planner")
    if target_date and review_date and review_date > target_date:
        messages.error(request, "The review date cannot be later than the target date.")
        return redirect("ai_engine:school_improvement_planner")

    baseline, error = SchoolImprovementPlannerService.parse_optional_decimal(
        request.POST.get("baseline_value"), "Baseline"
    )
    if error:
        messages.error(request, error)
        return redirect("ai_engine:school_improvement_planner")
    target, error = SchoolImprovementPlannerService.parse_optional_decimal(
        request.POST.get("target_value"), "Target"
    )
    if error:
        messages.error(request, error)
        return redirect("ai_engine:school_improvement_planner")
    from ai_engine.views.management_actions import _find_eligible_assignee
    owner, error = _find_eligible_assignee(
        school, domain, request.POST.get("owner_id")
    )
    if error:
        messages.error(request, error)
        return redirect("ai_engine:school_improvement_planner")

    SchoolImprovementPlan.objects.create(
        school=school,
        domain=domain,
        title=title[:220],
        problem_statement=problem,
        objective=objective,
        evidence_summary=(request.POST.get("evidence_summary") or "").strip(),
        source_reference=(request.POST.get("source_reference") or "").strip()[:255],
        baseline_value=baseline,
        target_value=target,
        measurement_unit=(request.POST.get("measurement_unit") or "%").strip()[:30],
        success_measure=success_measure,
        priority=priority,
        start_date=start_date,
        target_date=target_date,
        review_date=review_date,
        owner=owner,
        created_by=request.user,
        status="DRAFT",
    )
    messages.success(request, "Improvement plan saved as a draft. It requires manager approval.")
    return redirect("ai_engine:school_improvement_planner")


@login_required
@require_POST
def create_suggested_school_improvement_plans(request):
    school, domains, manageable = _planner_context(request)
    if not school:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Permission denied.")

    try:
        data = SchoolImprovementPlannerService.build_suggestions(school, request.user)
    except PermissionError:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Permission denied.")

    created = 0
    for item in data["suggestions"]:
        if item["domain"] not in manageable:
            continue
        reference = "{} | {}".format(
            item.get("source_reference", ""),
            item.get("current_period", ""),
        )[:255]
        if SchoolImprovementPlan.objects.filter(
            school=school,
            source_reference=reference,
            status__in=("DRAFT", "APPROVED", "IN_PROGRESS", "ON_HOLD"),
        ).exists():
            continue
        SchoolImprovementPlan.objects.create(
            school=school,
            domain=item["domain"],
            title=item["title"],
            problem_statement=item["problem_statement"],
            objective=item["objective"],
            evidence_summary=item["evidence_summary"],
            source_reference=reference,
            baseline_value=item["baseline_value"],
            target_value=item["target_value"],
            measurement_unit=item["measurement_unit"],
            success_measure=item["success_measure"],
            priority=item["priority"],
            status="DRAFT",
            start_date=timezone.localdate(),
            target_date=item["target_date"],
            review_date=item["review_date"],
            created_by=request.user,
        )
        created += 1

    if created:
        messages.success(
            request,
            "{} evidence-based draft plan(s) created. Review and approve them before implementation.".format(created),
        )
    else:
        messages.info(
            request,
            "No new draft plans were created. There may be no measurable declines, or matching plans already exist.",
        )
    return redirect("ai_engine:school_improvement_planner")


@login_required
@require_POST
def approve_school_improvement_plan(request, plan_id):
    school, domains, manageable = _planner_context(request)
    if not school:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Permission denied.")
    plan = _plan_for_user(request, plan_id, school, domains)
    if plan.domain not in manageable:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("You cannot approve plans in this area.")
    if plan.status != "DRAFT":
        messages.warning(request, "Only draft plans can be approved.")
        return redirect("ai_engine:school_improvement_planner")

    from ai_engine.views.management_actions import _can_manage
    if not _can_manage(request.user, plan.domain, domains):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("You cannot create a management action in this area.")

    with transaction.atomic():
        action = SchoolManagementAction.objects.create(
            school=school,
            domain=plan.domain,
            title=plan.title[:220],
            description=plan.objective,
            priority=plan.priority,
            status="PENDING",
            origin="MANUAL",
            evidence_summary=plan.evidence_summary or plan.problem_statement,
            source_reference=plan.source_reference,
            success_measure=plan.success_measure,
            assigned_to=plan.owner,
            due_date=plan.target_date,
            review_date=plan.review_date,
            created_by=request.user,
            updated_by=request.user,
        )
        plan.status = "APPROVED"
        plan.approved_by = request.user
        plan.approved_at = timezone.now()
        plan.management_action = action
        plan.save(update_fields=[
            "status", "approved_by", "approved_at", "management_action", "updated_at"
        ])
        SchoolManagementActionUpdate.objects.create(
            action=action,
            event_type="CREATED",
            note="Created from the approved school improvement plan.",
            new_status="PENDING",
            created_by=request.user,
        )

    messages.success(
        request,
        "Plan approved and linked to the school management action register."
    )
    return redirect("ai_engine:school_improvement_planner")


@login_required
@require_POST
def update_school_improvement_plan_status(request, plan_id):
    school, domains, manageable = _planner_context(request)
    if not school:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Permission denied.")
    plan = _plan_for_user(request, plan_id, school, domains)
    if plan.domain not in manageable:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("You cannot update plans in this area.")

    new_status = (request.POST.get("status") or "").upper()
    allowed = {"IN_PROGRESS", "ON_HOLD", "COMPLETED", "CANCELLED"}
    if new_status not in allowed or plan.status == "DRAFT":
        messages.error(request, "Choose a valid status for an approved plan.")
        return redirect("ai_engine:school_improvement_planner")
    if new_status in {"APPROVED", "IN_PROGRESS", "ON_HOLD", "COMPLETED"} and not plan.management_action_id:
        messages.error(request, "Approve the plan first so it is linked to the management action register.")
        return redirect("ai_engine:school_improvement_planner")

    previous_plan_status = plan.status
    plan.status = new_status
    if new_status == "COMPLETED":
        plan.progress_percent = 100
    with transaction.atomic():
        plan.save(update_fields=["status", "progress_percent", "updated_at"])
        if plan.management_action_id:
            action = plan.management_action
            previous_action_status = action.status
            action_status = {
                "APPROVED": "PENDING",
                "IN_PROGRESS": "IN_PROGRESS",
                "ON_HOLD": "BLOCKED",
                "COMPLETED": "COMPLETED",
                "CANCELLED": "CANCELLED",
            }[new_status]
            action.status = action_status
            action.completed_at = timezone.now() if action_status == "COMPLETED" else None
            action.updated_by = request.user
            action.save(update_fields=["status", "completed_at", "updated_by", "updated_at"])
            if previous_action_status != action_status:
                SchoolManagementActionUpdate.objects.create(
                    action=action,
                    event_type="STATUS",
                    note="Status synchronized from school improvement plan ({}).".format(
                        previous_plan_status
                    ),
                    previous_status=previous_action_status,
                    new_status=action_status,
                    created_by=request.user,
                )
    messages.success(request, "Improvement plan status and linked management action updated.")
    return redirect("ai_engine:school_improvement_planner")


@login_required
@require_POST
def add_school_improvement_progress(request, plan_id):
    school, domains, manageable = _planner_context(request)
    if not school:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Permission denied.")
    plan = _plan_for_user(request, plan_id, school, domains)

    from ai_engine.views.management_actions import _can_manage
    can_manage = _can_manage(request.user, plan.domain, domains)
    if plan.status not in {"APPROVED", "IN_PROGRESS", "ON_HOLD"}:
        messages.error(request, "Progress can only be recorded for an approved, active plan.")
        return redirect("ai_engine:school_improvement_planner")
    if not can_manage and request.user not in (plan.owner, plan.created_by):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("You are not authorized to update this plan.")

    try:
        progress = int(request.POST.get("progress_percent", ""))
    except (TypeError, ValueError):
        progress = -1
    note = (request.POST.get("update_note") or "").strip()
    if progress < 0 or progress > 100 or not note:
        messages.error(request, "Enter progress from 0 to 100 and provide an evidence note.")
        return redirect("ai_engine:school_improvement_planner")

    current_value, error = SchoolImprovementPlannerService.parse_optional_decimal(
        request.POST.get("current_value"), "Current value"
    )
    if error:
        messages.error(request, error)
        return redirect("ai_engine:school_improvement_planner")

    with transaction.atomic():
        SchoolImprovementProgress.objects.create(
            plan=plan,
            progress_percent=progress,
            current_value=current_value,
            update_note=note,
            evidence_reference=(request.POST.get("evidence_reference") or "").strip()[:500],
            next_step=(request.POST.get("next_step") or "").strip(),
            recorded_by=request.user,
        )
        plan.progress_percent = progress
        if current_value is not None:
            plan.current_value = current_value
        if plan.status == "APPROVED":
            plan.status = "IN_PROGRESS"
        plan.save(update_fields=[
            "progress_percent", "current_value", "status", "updated_at"
        ])
        if plan.management_action_id and plan.management_action.status == "PENDING":
            action = plan.management_action
            action.status = "IN_PROGRESS"
            action.updated_by = request.user
            action.save(update_fields=["status", "updated_by", "updated_at"])
            SchoolManagementActionUpdate.objects.create(
                action=action,
                event_type="STATUS",
                note="Moved to in progress from school improvement plan progress update.",
                previous_status="PENDING",
                new_status="IN_PROGRESS",
                created_by=request.user,
            )

    messages.success(request, "Progress evidence recorded and linked action synchronized.")
    return redirect("ai_engine:school_improvement_planner")


@login_required
@require_POST
def add_school_improvement_milestone(request, plan_id):
    """Add a dated milestone to a plan the user is authorized to manage."""
    school, domains, manageable = _planner_context(request)
    if not school:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Permission denied.")
    plan = _plan_for_user(request, plan_id, school, domains)
    from ai_engine.views.management_actions import _can_manage
    can_manage = _can_manage(request.user, plan.domain, domains)
    if not can_manage and request.user not in (plan.owner, plan.created_by):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("You are not authorized to add milestones to this plan.")
    if plan.status not in {"APPROVED", "IN_PROGRESS", "ON_HOLD"}:
        messages.error(request, "Milestones can only be added to approved plans.")
        return redirect("ai_engine:school_improvement_planner")

    title = (request.POST.get("title") or "").strip()
    if not title:
        messages.error(request, "Enter a milestone title.")
        return redirect("ai_engine:school_improvement_planner")
    due_raw = (request.POST.get("due_date") or "").strip()
    due_date = parse_date(due_raw) if due_raw else None
    if due_raw and not due_date:
        messages.error(request, "Enter a valid milestone due date.")
        return redirect("ai_engine:school_improvement_planner")
    SchoolImprovementMilestone.objects.create(
        plan=plan,
        title=title[:220],
        description=(request.POST.get("description") or "").strip(),
        due_date=due_date,
        created_by=request.user,
    )
    messages.success(request, "Improvement milestone added.")
    return redirect("ai_engine:school_improvement_planner")


@login_required
@require_POST
def update_school_improvement_milestone(request, plan_id, milestone_id):
    """Update milestone state while retaining completion evidence and audit fields."""
    school, domains, manageable = _planner_context(request)
    if not school:
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("Permission denied.")
    plan = _plan_for_user(request, plan_id, school, domains)
    from ai_engine.views.management_actions import _can_manage
    can_manage = _can_manage(request.user, plan.domain, domains)
    if not can_manage and request.user not in (plan.owner, plan.created_by):
        from django.http import HttpResponseForbidden
        return HttpResponseForbidden("You are not authorized to update this milestone.")

    milestone = get_object_or_404(SchoolImprovementMilestone, pk=milestone_id, plan=plan)
    new_status = (request.POST.get("status") or "").upper()
    allowed = {"PENDING", "IN_PROGRESS", "COMPLETED", "CANCELLED"}
    if new_status not in allowed:
        messages.error(request, "Choose a valid milestone status.")
        return redirect("ai_engine:school_improvement_planner")
    completion_note = (request.POST.get("completion_note") or "").strip()
    evidence_reference = (request.POST.get("evidence_reference") or "").strip()[:500]
    if new_status == "COMPLETED" and not completion_note:
        messages.error(request, "Provide a completion note before completing a milestone.")
        return redirect("ai_engine:school_improvement_planner")

    milestone.status = new_status
    milestone.completion_note = completion_note
    milestone.evidence_reference = evidence_reference
    if new_status == "COMPLETED":
        milestone.completed_at = milestone.completed_at or timezone.now()
        milestone.completed_by = request.user
    else:
        milestone.completed_at = None
        milestone.completed_by = None
    milestone.save(update_fields=[
        "status", "completion_note", "evidence_reference",
        "completed_at", "completed_by", "updated_at",
    ])
    messages.success(request, "Milestone updated.")
    return redirect("ai_engine:school_improvement_planner")
