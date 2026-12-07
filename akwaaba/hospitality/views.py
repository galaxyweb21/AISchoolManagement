from django.contrib.auth.decorators import login_required
from accounts.permissions import can, link_if, require
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from datetime import timedelta, date

from core.crud import Crud, fail, kpi, ok, register

from . import selectors
from .models import Feedback, Guest, GuestRequest, Reservation


def res_kpis(request, qs):
    t = date.today()
    return [kpi("Reservations", qs.count(), "bi-calendar-check"),
            kpi("Arrivals today", qs.filter(check_in=t, status__in=("pending", "confirmed")).count(), "bi-box-arrow-in-right", "success"),
            kpi("In house", qs.filter(status="checked_in").count(), "bi-person-fill", "primary"),
            kpi("Departures today", qs.filter(check_out=t, status="checked_in").count(), "bi-box-arrow-right", "warning"),
            kpi("High no-show risk", qs.filter(status__in=("pending", "confirmed"), ai_noshow_risk__gte=0.6).count(), "bi-exclamation-triangle", "danger")]


CFGS = [
    register(Crud(model=Reservation, slug="reservations", app="hospitality", sections=[("Stay", ["guest", "hotel", "room_type", "room"]), ("Dates & party", ["check_in", "check_out", "adults", "children"]), ("Booking & payment", ["status", "source", "rate", "deposit"]), ("Notes", ["special_requests"])], title="Reservation", plural="Reservations", icon="bi-calendar2-check",
                  section="Front Office",
                  fields=["guest", "hotel", "room_type", "room", "check_in", "check_out", "adults", "children", "status", "source", "rate", "deposit", "special_requests"],
                  columns=["code", "guest", "room_type", "room", "check_in", "check_out", "nights", "status", "source", "ai_noshow_risk", "total"],
                  search=["code", "guest__first_name", "guest__last_name"], filters=["status", "source", "hotel"],
                  select_related=["guest", "room_type", "room"], order_by="-check_in", kpis=res_kpis,
                  create_page="booking_wizard", create_query="mode=existing",
                  actions=[{"label": "Check in", "url_name": "check_in", "icon": "bi-box-arrow-in-right", "color": "success",
                            "when": lambda o: o.status in ("pending", "confirmed")},
                           {"label": "Check out", "url_name": "checkout_page", "icon": "bi-box-arrow-right", "color": "warning", "method": "get", "same_tab": True,
                            "when": lambda o: o.status == "checked_in"}])),
    register(Crud(model=Guest, slug="guests", app="hospitality", create_page="booking_wizard", create_query="mode=new", sections=[("Identity", ["first_name", "last_name", "nationality", "id_number"]), ("Contact", ["email", "phone", "language"]), ("Loyalty & notes", ["vip", "loyalty_points", "notes"])], title="Guest", plural="Guests", icon="bi-person-hearts", section="Front Office",
                  fields=["first_name", "last_name", "email", "phone", "language", "nationality", "id_number", "vip", "loyalty_points", "notes"],
                  columns=["full_name", "email", "phone", "nationality", "vip", "loyalty_points"],
                  search=["first_name", "last_name", "email", "phone"], filters=["vip"], order_by="last_name")),
    register(Crud(model=GuestRequest, slug="requests", app="hospitality", title="Guest request", plural="Guest Requests", icon="bi-bell",
                  section="Front Office", fields=["guest", "reservation", "category", "description", "priority", "status"],
                  columns=["guest", "category", "description", "priority", "status", "created_at"], search=["description", "guest__last_name"],
                  filters=["status", "priority", "category"], select_related=["guest"],
                  choice_filters={"guest": selectors.guest_choices, "reservation": selectors.reservation_choices})),
    register(Crud(model=Feedback, slug="feedback", app="hospitality", title="Feedback", plural="Guest Feedback", icon="bi-chat-heart",
                  section="Front Office", fields=["guest", "rating", "channel", "comment"],
                  columns=["guest", "rating", "channel", "comment", "sentiment_label", "topics"], search=["comment", "topics"],
                  filters=["rating", "channel"], select_related=["guest"])),
]
