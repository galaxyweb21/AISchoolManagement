"""In-app notifications + the check-out watcher."""
import logging
from datetime import timedelta

from django.core.cache import cache
from django.urls import reverse
from django.utils import timezone

from accounts.models import User

from . import mail
from .models import Notification

log = logging.getLogger(__name__)
FRONT_ROLES = ("admin", "manager", "front_desk")


def recipients(org, roles):
    return User.objects.filter(organization=org, is_active=True, role__in=roles)


def notify(org, title, body="", params=None, link="", level="info", kind="", key="", roles=FRONT_ROLES, email=False):
    """Create one notification per recipient (skipping ones that already have this key); optionally email them too."""
    params = params or {}
    created = 0
    for u in recipients(org, roles):
        if key and Notification.objects.filter(user=u, key=key).exists():
            continue
        Notification.objects.create(organization=org, user=u, title=title, body=body, params=params, link=link, level=level, kind=kind, key=key)
        created += 1
        if email:
            lang = u.language or "en"
            subject = mail.text_for(lang, org, title).format(**params) if params else mail.text_for(lang, org, title)
            text = mail.text_for(lang, org, body).format(**params) if body else ""
            mail.send_staff_alert(u, subject, text, link)
    return created


def _room(res):
    return res.room.number if res.room_id else "—"


def run_due_checks(org=None, now=None):
    """Check-out watcher: morning summary, 'due soon', 'time reached' and hourly 'overdue' alerts (staff + optional guest emails)."""
    from billing import services as bs
    from hospitality.models import Reservation
    from organization.models import Organization
    now = now or timezone.now()
    sent = 0
    for o in ([org] if org else Organization.objects.filter(is_active=True)):
        today = timezone.localtime(now).date()
        due_today = list(Reservation.objects.filter(organization=o, status="checked_in", check_out__lte=today).select_related("guest", "hotel", "room", "room_type"))
        if not due_today:
            continue
        if timezone.localtime(now).hour >= 6:
            rooms = ", ".join(sorted(_room(r) for r in due_today if r.check_out == today)) or "—"
            if any(r.check_out == today for r in due_today):
                sent += notify(o, "{n} guest(s) due to check out today", "Rooms: {rooms}", {"n": sum(r.check_out == today for r in due_today), "rooms": rooms},
                               link=reverse("hospitality:reservations_list") + "?status=checked_in", level="info", kind="departures", key=f"departures:{o.pk}:{today}")
        for r in due_today:
            deadline = bs.effective_checkout_dt(r)
            pol = bs.late_policy_for(o, r.hotel)
            remind_at = deadline - timedelta(minutes=o.checkout_reminder_minutes)
            if now < remind_at:
                continue
            link = reverse("hospitality:checkout_page", args=[r.pk])
            inv = bs.ensure_folio(r)
            params = {"room": _room(r), "guest": r.guest.full_name, "time": timezone.localtime(deadline).strftime("%H:%M"), "balance": f"{inv.balance:,.2f}"}
            grace_end = deadline + timedelta(minutes=pol.grace_minutes)
            if now < deadline:
                stage, level, hour_n = "soon", "info", 0
                title, body = "Check-out soon · Room {room} · {guest}", "Check-out time is {time}. Balance due: GH₵{balance}."
            elif now < max(grace_end, deadline + timedelta(minutes=1)):
                stage, level, hour_n = "due", "warning", 0
                title, body = "Check-out time reached · Room {room} · {guest}", "Check-out time was {time}. Balance due: GH₵{balance}."
            else:
                hour_n = min(int((now - grace_end).total_seconds() // 3600), 12)
                stage, level = "overdue", "danger"
                fee = bs.late_checkout_fee(r, now)
                params.update(fee=f"{fee['amount']:,.2f}", late=f"{fee['minutes_late'] // 60}h{fee['minutes_late'] % 60:02d}m")
                title, body = "Late check-out · Room {room} · {guest}", "{late} past check-out time. Late fee so far: GH₵{fee}. Balance due: GH₵{balance}."
            key = f"checkout:{r.pk}:{stage}:{hour_n}"
            first_overdue = stage == "overdue" and not Notification.objects.filter(organization=o, kind="checkout", key__startswith=f"checkout:{r.pk}:overdue:").exists()
            made = notify(o, title, body, params, link=link, level=level, kind="checkout", key=key, email=(stage == "due" or first_overdue))
            if made:
                sent += made
                if stage == "soon" or first_overdue:                 # the guest hears once before and once after the deadline
                    mail.send_reminder(r, stage)
                if inv.balance > 0 and stage != "soon":
                    notify(o, "Unpaid balance at check-out · Room {room} · {guest}", "Balance due: GH₵{balance}.", params, link=link, level="warning",
                           kind="balance", key=f"balance:{r.pk}:{stage}:{hour_n}", roles=("finance",))
                if stage in ("due", "overdue") and r.room_id:
                    notify(o, "Room {room} check-out is due – prepare for cleaning", "", params, link=reverse("housekeeping:tasks_list"), level="info",
                           kind="housekeeping", key=f"hk:{r.pk}:{stage}", roles=("housekeeping",))
    return sent


def tick():
    """Lightweight scheduler: runs at most once a minute whenever a browser polls, so it works without cron (cron is still recommended)."""
    if not cache.add("akwaaba:tick", 1, 60):
        return False
    try:
        from organization import tenant
        with tenant.unscoped():                       # the watcher serves every organization, whoever's page triggered it
            run_due_checks()
            mail.retry_failed()
    except Exception as exc:  # the watcher must never take a page down
        log.warning("scheduler tick failed: %s", exc)
    return True
