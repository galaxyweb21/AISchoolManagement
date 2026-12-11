from datetime import date

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.dateparse import parse_date
from django.views.decorators.http import require_POST

from ai_engine.models import SchoolManagementAction, SchoolManagementActionUpdate
from ai_engine.services.permissions import get_ai_permissions
from ai_engine.services.management_action_intelligence import ManagementActionIntelligence


# A role may manage actions only in its designated operational areas.
# The user's AI data permissions are checked separately in _can_manage.
MANAGEMENT_ROLE_DOMAINS = {
    "SUPER_ADMIN": frozenset({
        "attendance", "academics", "finance", "staff", "operations", "general",
    }),
    "SCHOOL_ADMIN": frozenset({
        "attendance", "academics", "finance", "staff", "operations", "general",
    }),
    "HEADMASTER": frozenset({
        "attendance", "academics", "staff", "operations", "general",
    }),
    "PRINCIPAL": frozenset({
        "attendance", "academics", "staff", "operations", "general",
    }),
    "HOD": frozenset({"academics"}),
    "BURSAR": frozenset({"finance"}),
}
DOMAIN_PERMISSION_FIELDS = {
    "attendance": ("can_view_attendance",),
    "academics": ("can_view_student_results", "can_view_class_results", "can_view_classes"),
    "finance": ("can_view_finance", "can_view_fees"),
    "staff": ("can_view_staff",),
    "operations": ("can_view_school_intelligence",),
    "general": ("can_view_school_intelligence",),
}


def _allowed_domains(user):
    permissions = get_ai_permissions(user)
    allowed = []
    for domain, fields in DOMAIN_PERMISSION_FIELDS.items():
        if any(bool(getattr(permissions, field, False)) for field in fields):
            allowed.append(domain)
    return allowed


def _school_context(request):
    school = getattr(request.user, "school", None)
    if not school:
        return None, [], None
    domains = _allowed_domains(request.user)
    return school, domains, get_ai_permissions(request.user)


def _visible_actions(request, school, domains):
    if not domains:
        return SchoolManagementAction.objects.none()
    queryset = SchoolManagementAction.objects.filter(
        school=school, domain__in=domains
    )
    role = getattr(request.user, "role", "")
    if role in {"SUPER_ADMIN", "SCHOOL_ADMIN", "HEADMASTER", "PRINCIPAL", "BURSAR", "ACCOUNTANT"}:
        # These roles have school-wide authority only within their allowed
        # domains (e.g. Bursar/Accountant remain finance-scoped).
        pass
    else:
        # Department/assigned roles do not receive an unfiltered school-wide
        # action register merely because they can view one data domain.
        queryset = queryset.filter(Q(assigned_to=request.user) | Q(created_by=request.user))
    return queryset.select_related("assigned_to", "created_by", "updated_by", "school")


def _can_manage(user, domain, domains):
    role = str(getattr(user, "role", "") or "").upper().strip()
    permitted_domains = MANAGEMENT_ROLE_DOMAINS.get(role, ())
    return domain in domains and domain in permitted_domains


def _find_eligible_assignee(school, domain, assignee_id):
    if not assignee_id:
        return None, None
    User = get_user_model()
    try:
        user = User.objects.filter(
            pk=assignee_id, school=school, is_active=True
        ).exclude(role__in=("STUDENT", "PARENT")).first()
    except (TypeError, ValueError, ValidationError):
        return None, "Choose a valid staff account from this school."
    if not user or domain not in _allowed_domains(user):
        return None, "Choose an active staff account in this school with access to the selected action area."
    return user, None


def _parse_optional_date(raw, label):
    raw = (raw or "").strip()
    if not raw:
        return None, None
    try:
        parsed = parse_date(raw)
    except (TypeError, ValueError):
        parsed = None
    if not parsed:
        return None, "{} is invalid. Use the date picker.".format(label)
    return parsed, None


@login_required
def management_actions(request):
    school, domains, permissions = _school_context(request)
    if not school or not domains:
        messages.error(request, "You do not have permission to access management actions.")
        return redirect("dashboard:dashboard")

    actions = _visible_actions(request, school, domains)
    today = timezone.localdate()
    intelligence = ManagementActionIntelligence.build(actions, today=today)
    summary = {
        "total": actions.count(),
        "pending": actions.filter(status="PENDING").count(),
        "in_progress": actions.filter(status="IN_PROGRESS").count(),
        "blocked": actions.filter(status="BLOCKED").count(),
        "completed": actions.filter(status="COMPLETED").count(),
        "overdue": actions.filter(
            due_date__lt=today, status__in=("PENDING", "IN_PROGRESS", "BLOCKED")
        ).count(),
    }
    status = request.GET.get("status", "").strip().upper()
    domain = request.GET.get("domain", "").strip().lower()
    priority = request.GET.get("priority", "").strip().upper()
    search = request.GET.get("q", "").strip()
    filtered = actions
    if status in dict(SchoolManagementAction.STATUS_CHOICES):
        filtered = filtered.filter(status=status)
    if domain in domains:
        filtered = filtered.filter(domain=domain)
    if priority in dict(SchoolManagementAction.PRIORITY_CHOICES):
        filtered = filtered.filter(priority=priority)
    if search:
        filtered = filtered.filter(
            Q(title__icontains=search)
            | Q(description__icontains=search)
            | Q(evidence_summary__icontains=search)
            | Q(assigned_to__first_name__icontains=search)
            | Q(assigned_to__last_name__icontains=search)
        )

    page_obj = Paginator(filtered, 20).get_page(request.GET.get("page"))
    manageable_domains = [
        item for item in domains if _can_manage(request.user, item, domains)
    ]
    return render(request, "ai_engine/management_actions.html", {
        "actions": page_obj,
        "page_obj": page_obj,
        "summary": summary,
        "domains": [(value, label) for value, label in SchoolManagementAction.DOMAIN_CHOICES if value in domains],
        "manageable_domains": [(value, label) for value, label in SchoolManagementAction.DOMAIN_CHOICES if value in manageable_domains],
        "status_choices": SchoolManagementAction.STATUS_CHOICES,
        "priority_choices": SchoolManagementAction.PRIORITY_CHOICES,
        "selected_status": status,
        "selected_domain": domain,
        "selected_priority": priority,
        "search": search,
        "can_create": bool(manageable_domains),
        "today": today,
        "action_intelligence": intelligence,
    })


@login_required
@require_POST
def create_management_action(request):
    school, domains, _permissions = _school_context(request)
    domain = request.POST.get("domain", "general").strip().lower()
    if not school or not _can_manage(request.user, domain, domains):
        messages.error(request, "You are not authorized to create an action in that area.")
        return redirect("ai_engine:management_actions")

    title = request.POST.get("title", "").strip()
    description = request.POST.get("description", "").strip()
    if not title or not description:
        messages.error(request, "Enter an action title and description.")
        return redirect("ai_engine:management_actions")

    due_date, error = _parse_optional_date(request.POST.get("due_date"), "Due date")
    if error:
        messages.error(request, error)
        return redirect("ai_engine:management_actions")
    review_date, error = _parse_optional_date(request.POST.get("review_date"), "Review date")
    if error:
        messages.error(request, error)
        return redirect("ai_engine:management_actions")
    if due_date and review_date and review_date > due_date:
        messages.error(request, "The review date cannot be later than the due date.")
        return redirect("ai_engine:management_actions")

    priority = request.POST.get("priority", "MEDIUM").upper()
    if priority not in dict(SchoolManagementAction.PRIORITY_CHOICES):
        priority = "MEDIUM"
    origin = request.POST.get("origin", "MANUAL").upper()
    if origin not in dict(SchoolManagementAction.ORIGIN_CHOICES):
        origin = "MANUAL"
    evidence_summary = request.POST.get("evidence_summary", "").strip()
    if origin == "COPILOT_REVIEWED" and not evidence_summary:
        messages.error(request, "Add the supporting evidence before marking this as a reviewed Copilot recommendation.")
        return redirect("ai_engine:management_actions")

    assignee_id = request.POST.get("assigned_to", "").strip()
    assigned_to, assignee_error = _find_eligible_assignee(school, domain, assignee_id)
    if assignee_error:
        messages.error(request, assignee_error)
        return redirect("ai_engine:management_actions")

    action = SchoolManagementAction.objects.create(
        school=school,
        domain=domain,
        title=title[:220],
        description=description,
        priority=priority,
        origin=origin,
        evidence_summary=evidence_summary,
        source_reference=request.POST.get("source_reference", "").strip()[:255],
        success_measure=request.POST.get("success_measure", "").strip(),
        assigned_to=assigned_to,
        due_date=due_date,
        review_date=review_date,
        created_by=request.user,
        updated_by=request.user,
    )
    SchoolManagementActionUpdate.objects.create(
        action=action,
        event_type="CREATED",
        note="Action created{}".format(" and assigned to {}.".format(assigned_to.get_full_name() or assigned_to.username) if assigned_to else "."),
        new_status=action.status,
        created_by=request.user,
    )
    messages.success(request, "Management action created and added to the school action register.")
    return redirect("ai_engine:management_action_detail", action_id=action.id)


@login_required
def management_action_detail(request, action_id):
    school, domains, _permissions = _school_context(request)
    if not school or not domains:
        messages.error(request, "You do not have permission to view this action.")
        return redirect("dashboard:dashboard")
    action = get_object_or_404(
        _visible_actions(request, school, domains).prefetch_related("updates__created_by"),
        pk=action_id,
    )
    can_manage = _can_manage(request.user, action.domain, domains)
    can_update = can_manage or action.assigned_to_id == request.user.pk
    assignees = []
    if can_manage:
        User = get_user_model()
        candidates = User.objects.filter(
            school=school, is_active=True
        ).exclude(role__in=("STUDENT", "PARENT")).order_by("first_name", "last_name", "username")
        assignees = [user for user in candidates if action.domain in _allowed_domains(user)]
    return render(request, "ai_engine/management_action_detail.html", {
        "action": action,
        "updates": action.updates.all(),
        "can_manage": can_manage,
        "can_update": can_update,
        "assignees": assignees,
        "status_choices": SchoolManagementAction.STATUS_CHOICES,
        "priority_choices": SchoolManagementAction.PRIORITY_CHOICES,
        "today": timezone.localdate(),
    })


@login_required
@require_POST
def update_management_action(request, action_id):
    school, domains, _permissions = _school_context(request)
    if not school or not domains:
        messages.error(request, "You do not have permission to update this action.")
        return redirect("dashboard:dashboard")
    action = get_object_or_404(
        _visible_actions(request, school, domains),
        pk=action_id,
    )
    can_manage = _can_manage(request.user, action.domain, domains)
    if not (can_manage or action.assigned_to_id == request.user.pk):
        messages.error(request, "Only an authorized manager or the assigned staff member can update this action.")
        return redirect("ai_engine:management_action_detail", action_id=action.id)

    note = request.POST.get("note", "").strip()
    if not note:
        messages.error(request, "Add a progress note so the action history remains auditable.")
        return redirect("ai_engine:management_action_detail", action_id=action.id)

    previous_status = action.status
    new_status = request.POST.get("status", previous_status).upper()
    if new_status not in dict(SchoolManagementAction.STATUS_CHOICES):
        messages.error(request, "Choose a valid action status.")
        return redirect("ai_engine:management_action_detail", action_id=action.id)
    assigned_transitions = {
        "PENDING": {"IN_PROGRESS", "BLOCKED", "COMPLETED"},
        "IN_PROGRESS": {"BLOCKED", "COMPLETED"},
        "BLOCKED": {"IN_PROGRESS", "COMPLETED"},
        "COMPLETED": set(),
        "CANCELLED": set(),
    }
    if not can_manage and new_status != previous_status and new_status not in assigned_transitions.get(previous_status, set()):
        messages.error(request, "That status transition requires an authorized manager.")
        return redirect("ai_engine:management_action_detail", action_id=action.id)

    event_type = "PROGRESS"
    if new_status != previous_status:
        event_type = "STATUS"

    assignment_note = ""
    management_changes = []
    with transaction.atomic():
        if can_manage:
            assignee_id = request.POST.get("assigned_to", "").strip()
            if "assigned_to" in request.POST:
                new_assignee = None
                if assignee_id:
                    new_assignee, assignee_error = _find_eligible_assignee(school, action.domain, assignee_id)
                    if assignee_error:
                        messages.error(request, assignee_error)
                        return redirect("ai_engine:management_action_detail", action_id=action.id)
                if action.assigned_to_id != getattr(new_assignee, "pk", None):
                    old_label = action.assigned_to.get_full_name() if action.assigned_to else "Unassigned"
                    new_label = (new_assignee.get_full_name() or new_assignee.username) if new_assignee else "Unassigned"
                    action.assigned_to = new_assignee
                    assignment_note = "Assignment changed from {} to {}.".format(old_label, new_label)

            if "priority" in request.POST:
                priority = request.POST.get("priority", "").upper()
                if priority not in dict(SchoolManagementAction.PRIORITY_CHOICES):
                    messages.error(request, "Choose a valid priority.")
                    return redirect("ai_engine:management_action_detail", action_id=action.id)
                if action.priority != priority:
                    management_changes.append("Priority changed from {} to {}.".format(action.priority, priority))
                action.priority = priority

            if "due_date" in request.POST:
                due_date, error = _parse_optional_date(request.POST.get("due_date"), "Due date")
                if error:
                    messages.error(request, error)
                    return redirect("ai_engine:management_action_detail", action_id=action.id)
                if action.due_date != due_date:
                    management_changes.append("Due date changed from {} to {}.".format(action.due_date or "not set", due_date or "not set"))
                action.due_date = due_date
            if "review_date" in request.POST:
                review_date, error = _parse_optional_date(request.POST.get("review_date"), "Review date")
                if error:
                    messages.error(request, error)
                    return redirect("ai_engine:management_action_detail", action_id=action.id)
                if action.review_date != review_date:
                    management_changes.append("Review date changed from {} to {}.".format(action.review_date or "not set", review_date or "not set"))
                action.review_date = review_date
            if action.due_date and action.review_date and action.review_date > action.due_date:
                messages.error(request, "The review date cannot be later than the due date.")
                return redirect("ai_engine:management_action_detail", action_id=action.id)
            if "success_measure" in request.POST:
                new_measure = request.POST.get("success_measure", "").strip()
                if action.success_measure != new_measure:
                    management_changes.append("Success measure updated.")
                action.success_measure = new_measure

        action.status = new_status
        action.updated_by = request.user
        if new_status == "COMPLETED":
            action.completed_at = action.completed_at or timezone.now()
        else:
            action.completed_at = None
        action.save()

        if assignment_note:
            SchoolManagementActionUpdate.objects.create(
                action=action, event_type="ASSIGNMENT", note=assignment_note,
                previous_status=previous_status, new_status=new_status, created_by=request.user,
            )
        if management_changes:
            SchoolManagementActionUpdate.objects.create(
                action=action, event_type="SCHEDULE",
                note=" ".join(management_changes),
                previous_status=previous_status, new_status=new_status,
                created_by=request.user,
            )
        SchoolManagementActionUpdate.objects.create(
            action=action,
            event_type=event_type,
            note=note,
            previous_status=previous_status if new_status != previous_status else "",
            new_status=new_status if new_status != previous_status else "",
            evidence_reference=request.POST.get("evidence_reference", "").strip()[:500],
            created_by=request.user,
        )

    messages.success(request, "Action progress has been recorded.")
    return redirect("ai_engine:management_action_detail", action_id=action.id)
