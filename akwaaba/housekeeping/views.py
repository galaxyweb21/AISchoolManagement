from django.contrib.auth.decorators import login_required
from accounts.permissions import can, link_if, require
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_POST

from core.crud import Crud, fail, kpi, ok, register

from .models import HousekeepingTask, MaintenanceRequest


def hk_kpis(request, qs):
    c = lambda s: qs.filter(status=s).count()
    return [kpi("Pending", c("pending"), "bi-hourglass", "warning"), kpi("In progress", c("in_progress"), "bi-play-circle", "primary"),
            kpi("Done", c("done") + c("verified"), "bi-check2-all", "success"),
            kpi("Urgent open", qs.filter(priority="urgent").exclude(status__in=("done", "verified")).count(), "bi-fire", "danger")]


CFGS = [
    register(Crud(model=HousekeepingTask, slug="tasks", app="housekeeping", title="Task", plural="Housekeeping Tasks", icon="bi-stars",
                  section="Housekeeping & Laundry", fields=["room", "task_type", "assigned_to", "priority", "status", "due_at", "notes"],
                  columns=["room", "task_type", "assigned_to", "priority", "status", "ai_priority_score", "due_at"], search=["room__number", "notes"],
                  filters=["status", "priority", "task_type", "assigned_to"], select_related=["room", "assigned_to"], order_by="-ai_priority_score", kpis=hk_kpis,
                  actions=[{"label": "Start", "url_name": "start", "icon": "bi-play-fill", "color": "primary", "when": lambda o: o.status == "pending"},
                           {"label": "Complete", "url_name": "complete", "icon": "bi-check2", "color": "success", "when": lambda o: o.status == "in_progress"}])),
    register(Crud(model=MaintenanceRequest, slug="maintenance", app="housekeeping", title="Maintenance request", plural="Maintenance",
                  icon="bi-tools", section="Housekeeping & Laundry", fields=["room", "title", "description", "priority", "status", "reported_by"],
                  columns=["title", "room", "priority", "status", "reported_by", "created_at"], search=["title", "description"], filters=["status", "priority"],
                  select_related=["room"])),
]


def _task(request, pk):
    return get_object_or_404(HousekeepingTask.objects.select_related("room"), pk=pk, organization=request.org)


@login_required
@require_POST
@require("housekeeping", "manage")
def start(request, pk):
    t = _task(request, pk)
    t.status = "in_progress"
    t.save()
    if t.room.status in ("dirty", "available"):
        t.room.status = "cleaning"
        t.room.save(update_fields=["status", "updated_at"])
    return ok(f"Started {t.room}.")


@login_required
@require_POST
@require("housekeeping", "manage")
def complete(request, pk):
    t = _task(request, pk)
    t.status = "done"
    t.save()
    if t.room.status in ("dirty", "cleaning"):
        t.room.status = "available"
        t.room.save(update_fields=["status", "updated_at"])
    return ok(f"{t.room} is clean and available.")
