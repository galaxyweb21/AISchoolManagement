from django.contrib.auth.decorators import login_required
from accounts.permissions import can, link_if, require
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.crud import Crud, inline, kpi, ok, register

from .models import Event, EventAttendee, EventTask, EventVendor, Venue


def ev_kpis(request, qs):
    now = timezone.now()
    return [kpi("Events", qs.count(), "bi-calendar-event"),
            kpi("Upcoming", qs.filter(start__gte=now).exclude(status__in=("cancelled", "completed")).count(), "bi-hourglass-top", "primary"),
            kpi("Confirmed", qs.filter(status="confirmed").count(), "bi-check2-circle", "success"),
            kpi("Pipeline (inquiry/proposal)", qs.filter(status__in=("inquiry", "proposal")).count(), "bi-funnel", "warning"),
            kpi("Expected guests", sum(e.expected_guests for e in qs.filter(start__gte=now)), "bi-people", "info")]


VENUE = register(Crud(model=Venue, slug="venues", app="event", title="Venue", plural="Venues", icon="bi-building-up", section="Events",
                      fields=["name", "hotel", "capacity", "daily_rate", "location", "features", "is_active"],
                      columns=["name", "hotel", "capacity", "daily_rate", "features", "is_active"], search=["name", "location"]))
EVENT = register(Crud(model=Event, slug="events", app="event", create_page="event_wizard", sections=[("Event", ["name", "event_type", "venue", "status"]), ("Client", ["client_name", "client_email", "client_phone"]), ("Schedule & scale", ["start", "end", "expected_guests"]), ("Finance", ["budget", "deposit"]), ("Notes", ["notes"])], title="Event", plural="Events", icon="bi-calendar-event", section="Events",
                      fields=["name", "event_type", "venue", "client_name", "client_email", "client_phone", "start", "end", "expected_guests", "budget", "deposit", "status", "notes"],
                      columns=["name", "event_type", "venue", "client_name", "start", "expected_guests", "budget", "status"],
                      search=["name", "client_name"], filters=["status", "event_type"], select_related=["venue"], order_by="-start",
                      detail_url="event_detail", kpis=ev_kpis))
TASK = register(Crud(model=EventTask, slug="tasks", app="event", title="Task", plural="Event Tasks", hidden=True,
                     fields=["event", "title", "assignee", "due_date", "status", "priority"], hidden_fields=["event"],
                     columns=["title", "assignee", "due_date", "priority", "status"]))
VENDOR = register(Crud(model=EventVendor, slug="vendors", app="event", title="Vendor", plural="Event Vendors", hidden=True,
                       fields=["event", "name", "service", "cost", "status", "contact"], hidden_fields=["event"],
                       columns=["name", "service", "cost", "status", "contact"]))
ATTENDEE = register(Crud(model=EventAttendee, slug="attendees", app="event", title="Attendee", plural="Attendees", hidden=True,
                         fields=["event", "name", "email", "ticket_type", "rsvp", "checked_in"], hidden_fields=["event"],
                         columns=["name", "email", "ticket_type", "rsvp", "checked_in"]))
CFGS = [EVENT, VENUE, TASK, VENDOR, ATTENDEE]


@login_required
@require("events", "view")
def event_detail(request, pk):
    from ai_engine.planner import plan_event
    ev = get_object_or_404(Event.objects.select_related("venue"), pk=pk, organization=request.org)
    p = {"event": ev.pk}
    return render(request, "event/event_detail.html", {
        "ev": ev, "plan": plan_event(ev),
        "tasks": inline(request, TASK, ev.tasks.select_related("assignee"), p),
        "vendors": inline(request, VENDOR, ev.vendors.all(), p),
        "attendees": inline(request, ATTENDEE, ev.attendees.all()[:50], p)})


@login_required
@require_POST
@require("events", "manage")
def generate_checklist(request, pk):
    from ai_engine.planner import generate_checklist as gen
    ev = get_object_or_404(Event, pk=pk, organization=request.org)
    n = gen(ev)
    return ok(f"AI generated {n} tasks." if n else "This event already has tasks.", reload=True)


@login_required
@require_POST
@require("events", "manage")
def event_invoice(request, pk):
    from billing.services import invoice_for_event
    ev = get_object_or_404(Event, pk=pk, organization=request.org)
    inv = invoice_for_event(ev)
    return ok(f"Invoice {inv.number} ready.", **link_if(request.user, "billing", reverse("billing:invoice_detail", args=[inv.pk])))
