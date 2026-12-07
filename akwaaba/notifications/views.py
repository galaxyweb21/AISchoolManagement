from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils.timesince import timesince
from django.views.decorators.http import require_POST

from accounts.permissions import require
from core.crud import Crud, kpi, ok, page_size, register

from . import mail, services
from .models import EmailLog, Notification


def _item(n):
    title, body = n.render()
    return {"id": n.pk, "title": title, "body": body, "level": n.level, "link": n.link, "read": n.is_read, "when": timesince(n.created_at) + " ago"}


@login_required
def feed(request):
    """Polled by the browser every minute: also drives the check-out watcher + email retries."""
    if request.org:
        services.tick()
    qs = Notification.objects.filter(user=request.user)
    return JsonResponse({"unread": qs.filter(is_read=False).count(), "items": [_item(n) for n in qs[:10]], "latest": qs.values_list("id", flat=True).first() or 0})


@login_required
@require_POST
def mark_read(request):
    ids = request.POST.getlist("id")
    qs = Notification.objects.filter(user=request.user, is_read=False)
    (qs.filter(pk__in=ids) if ids else qs).update(is_read=True)
    return ok("Marked as read.", unread=Notification.objects.filter(user=request.user, is_read=False).count())


@login_required
def inbox(request):
    qs = Notification.objects.filter(user=request.user)
    if request.GET.get("unread") == "1":
        qs = qs.filter(is_read=False)
    page = Paginator(qs, page_size(request)).get_page(request.GET.get("page"))
    return render(request, "notifications/inbox.html", {"page": page, "items": [{**_item(n), "obj": n} for n in page.object_list], "per": page.paginator.per_page,
                                                        "unread_only": request.GET.get("unread") == "1", "qs_params": "unread=1" if request.GET.get("unread") == "1" else "",
                                                        "qs_noper": "unread=1" if request.GET.get("unread") == "1" else ""})


@login_required
def open_item(request, pk):
    n = Notification.objects.filter(user=request.user, pk=pk).first()
    if not n:
        return redirect("notifications:inbox")
    n.is_read = True
    n.save(update_fields=["is_read", "updated_at"])
    return redirect(n.link or "notifications:inbox")


def email_kpis(request, qs):
    c = lambda s: qs.filter(status=s).count()
    return [kpi("Emails", qs.count(), "bi-envelope"), kpi("Sent", c("sent"), "bi-envelope-check", "success"),
            kpi("Waiting to retry", c("failed") + c("pending"), "bi-hourglass-split", "warning"), kpi("Gave up", c("skipped"), "bi-envelope-x", "danger")]


EMAILS = register(Crud(model=EmailLog, slug="emails", app="notifications", title="Email", plural="Email Outbox", icon="bi-envelope-paper", section="Administration",
                       columns=["created_at", "to_email", "subject", "kind", "status", "attempts", "error"], search=["to_email", "subject", "error"],
                       filters=["status", "kind"], order_by="-created_at", allow_create=False, allow_edit=False, allow_delete=False, kpis=email_kpis,
                       actions=[{"label": "Retry", "url_name": "retry_email", "icon": "bi-arrow-repeat", "color": "primary", "when": lambda o: o.status in ("failed", "pending", "skipped")}]))
CFGS = [EMAILS]


@require("organization", "manage")
@require_POST
def retry_email(request, pk):
    rec = EmailLog.objects.filter(pk=pk, organization=request.org).first()
    if not rec:
        return JsonResponse({"ok": False, "message": "Not found."}, status=404)
    rec.status, rec.attempts = "failed", 0
    rec.save(update_fields=["status", "attempts", "updated_at"])
    sent = mail.deliver(rec.pk)
    return ok("Email sent." if sent else "Still can't send (no internet or email server?). It will keep retrying automatically.")
