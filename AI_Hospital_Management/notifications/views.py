from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST
from django.utils import timezone

from .models import Notification


@login_required
def inbox(request):
    qs = Notification.objects.filter(user=request.user).order_by("-created_at")

    # Mark all as seen when the inbox is opened
    unread_qs = qs.filter(status=Notification.Status.SENT)
    unread_count = unread_qs.count()

    return render(request, "notifications/inbox.html", {
        "notifications": qs[:100],
        "unread": unread_count,
    })


@require_POST
@login_required
def mark_all_read(request):
    Notification.objects.filter(
        user=request.user, status=Notification.Status.SENT
    ).update(status=Notification.Status.SENT, sent_at=timezone.now())
    return redirect("notifications:inbox")


@login_required
def detail(request, pk):
    notification = get_object_or_404(Notification, pk=pk, user=request.user)
    return render(request, "notifications/detail.html", {"notification": notification})