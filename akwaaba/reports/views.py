import csv
from datetime import date, timedelta

from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse
from django.shortcuts import redirect, render

from accounts.permissions import can, deny, require
from billing.views import _pdf

from .services import REPORTS


@require("reports", "view")
def index(request):
    if not request.org:
        return redirect("core:dashboard")
    return render(request, "reports/index.html", {"reports": [(k, v[0], v[1]) for k, v in REPORTS.items() if can(request.user, v[3])]})


@require("reports", "view")
def detail(request, slug):
    if not request.org:
        return redirect("core:dashboard")
    if slug not in REPORTS:
        raise Http404("Unknown report")
    title, icon, fn, module = REPORTS[slug]
    if not can(request.user, module):
        return deny(request, "Your role can't open this report.")
    try:
        start = date.fromisoformat(request.GET["start"])
        end = date.fromisoformat(request.GET["end"])
    except (KeyError, ValueError):
        end, start = date.today(), date.today() - timedelta(days=29)
    rep = fn(request.org, start, end)
    fmt = request.GET.get("format")
    if fmt == "csv":
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="{slug}-{start}-{end}.csv"'
        w = csv.writer(resp)
        w.writerow(rep["columns"])
        w.writerows(rep["rows"])
        return resp
    ctx = {"rep": rep, "slug": slug, "icon": icon, "start": start, "end": end, "org": request.org}
    if fmt == "pdf":
        return _pdf(request, "reports/report_pdf.html", ctx, f"{slug}.pdf")
    return render(request, "reports/detail.html", ctx)
