"""business/views.py — cleaned."""
from django.contrib import messages                    # ← was missing!
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render, redirect

from .forms import BusinessForm
from .models import Business
from .context_processors import sidebar_counts as _sidebar_counts_context

import json


@login_required
def sidebar_counts_api(request):
    """
    JSON endpoint used by the sidebar live-refresh poller.

    NOTE: context processors return model instances for some keys
    (e.g. `staff`), which are NOT JSON-serializable. This endpoint
    must return ONLY primitive ints/strings. We strip the `staff`
    key out so the poller doesn't blow up with a 500 on every tick.
    """
    data = _sidebar_counts_context(request) or {}
    # Drop non-serializable keys
    payload = {k: v for k, v in data.items() if isinstance(v, (int, float, str, bool)) or v is None}
    return JsonResponse(payload)


def business(request):
    form = BusinessForm()
    if request.method == "POST":
        form = BusinessForm(request.POST)
        if form.is_valid():
            instance = form.save(commit=False)
            if Business.objects.filter(name=instance.name).exists():
                messages.error(
                    request,
                    f"Sorry Business Name '{instance.name}' already exists"
                )
            else:
                instance.save()
                messages.success(request, "Business created successfully.")
                return redirect("/api/index/")   # dashboard index

    context = {
        "form": form,
        "title": "Register Business",
    }
    return render(request, "business/business.html", context)