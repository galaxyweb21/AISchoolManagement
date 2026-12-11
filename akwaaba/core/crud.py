"""Declarative CRUD engine: one `Crud(...)` config gives a model a searchable, filterable,
paginated list page, modal create/edit/delete forms, CSV export and row actions."""
import csv
from dataclasses import dataclass, field
from decimal import Decimal
from urllib.parse import urlencode

from django import forms
from django.contrib.auth.decorators import login_required
from django.core.exceptions import FieldDoesNotExist
from django.core.paginator import Paginator
from django.db.models import ProtectedError, Q
from django.forms import modelform_factory
from django.http import HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import get_object_or_404, render
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.safestring import mark_safe

REGISTRY = []

from accounts.permissions import can, deny  # noqa: E402

MODULE_MAP = {
    ("accounts", "staff"): "staff", ("organization", "profile"): "organization", ("organization", "departments"): "organization",
    ("hotels", "hotels"): "rooms", ("hotels", "room_types"): "rooms", ("hotels", "rooms"): "rooms",
    ("hospitality", "reservations"): "front_office", ("hospitality", "guests"): "front_office",
    ("hospitality", "requests"): "front_office", ("hospitality", "feedback"): "front_office",
    ("event", "events"): "events", ("event", "venues"): "events", ("event", "tasks"): "events",
    ("event", "vendors"): "events", ("event", "attendees"): "events",
    ("billing", "invoices"): "billing", ("billing", "payments"): "billing", ("billing", "invoice_items"): "billing",
    ("inventory", "items"): "inventory", ("inventory", "movements"): "inventory", ("inventory", "suppliers"): "inventory",
    ("housekeeping", "tasks"): "housekeeping", ("housekeeping", "maintenance"): "housekeeping",
    ("laundry", "orders"): "laundry", ("laundry", "prices"): "laundry",
    ("restaurant", "orders"): "restaurant", ("restaurant", "menu"): "restaurant", ("restaurant", "categories"): "restaurant",
    ("restaurant", "tables"): "restaurant", ("restaurant", "order_items"): "restaurant",
    ("pricelists", "requests"): "front_office", ("audit", "log"): "audit", ("billing", "discounts"): "billing", ("notifications", "emails"): "organization", ("billing", "late_policy"): "billing", ("billing", "late_tiers"): "billing",
}

BADGES = {
    "success": {"available", "confirmed", "paid", "done", "verified", "success", "completed", "delivered", "ready",
                "free", "positive", "booked", "resolved", "active", "yes", "online", "on final bill"},
    "primary": {"checked_in", "occupied", "in_progress", "washing", "drying", "ironing", "preparing", "doing",
                "sent", "proposal", "cleaning", "served", "billed"},
    "warning": {"pending", "dirty", "high", "reserved", "inquiry", "partially_paid", "open", "requested",
                "collected", "maintenance", "invited", "todo", "normal", "scheduled", "unbilled"},
    "danger": {"cancelled", "failed", "overdue", "urgent", "no_show", "negative", "out_of_order", "declined", "void", "expired", "used_up"},
    "secondary": {"draft", "low", "neutral", "checked_out", "adjustment", "inactive", "offline"},
}
BADGE_FIELDS = {"status", "priority", "sentiment_label", "segment", "rsvp", "channel", "billing"}
BADGE_LOOKUP = {v: k for k, vs in BADGES.items() for v in vs}


def kpi(label, value, icon="bi-graph-up", color="primary", prefix="", suffix=""):
    return {"label": label, "value": value, "icon": icon, "color": color, "prefix": prefix, "suffix": suffix}


class TenantModelForm(forms.ModelForm):
    """Modern form base: floating labels, pill selectors for short choice lists, date/time pickers,
    validation states, and every foreign key scoped to the current organization."""

    def __init__(self, *args, request=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.request = request
        org = getattr(request, "org", None)
        for f in self.fields.values():
            # short, required choice lists become segmented pills
            if (isinstance(f, forms.ChoiceField) and not isinstance(f, forms.ModelChoiceField)
                    and not isinstance(f.widget, forms.RadioSelect) and f.required):
                real = [c for c in f.choices if c[0] not in ("", None)]
                if 2 <= len(real) <= 5:
                    f.choices = real
                    f.widget = forms.RadioSelect(choices=real)
            w = f.widget
            if isinstance(w, forms.RadioSelect):
                w.attrs["class"] = "btn-check"
            elif isinstance(w, forms.CheckboxInput):
                w.attrs.update({"class": "form-check-input", "role": "switch"})
            elif isinstance(w, (forms.Select, forms.SelectMultiple)):
                w.attrs["class"] = "form-select"
            else:
                w.attrs["class"] = "form-control"
                w.attrs.setdefault("placeholder", " ")
            if isinstance(f, forms.DateTimeField):
                f.widget = forms.DateTimeInput(attrs={"type": "datetime-local", "class": "form-control", "placeholder": " "}, format="%Y-%m-%dT%H:%M")
                f.input_formats = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"]
            elif isinstance(f, forms.DateField):
                f.widget = forms.DateInput(attrs={"type": "date", "class": "form-control", "placeholder": " "}, format="%Y-%m-%d")
            elif isinstance(f, forms.TimeField):
                f.widget = forms.TimeInput(attrs={"type": "time", "class": "form-control", "placeholder": " "}, format="%H:%M")
            if isinstance(f.widget, forms.Textarea):
                f.widget.attrs["rows"] = 3
            if isinstance(f, forms.DecimalField):
                f.widget.attrs.setdefault("inputmode", "decimal")
            if org is not None and hasattr(f, "queryset"):
                if any(x.name == "organization" for x in f.queryset.model._meta.fields):
                    f.queryset = f.queryset.filter(organization=org)

    def full_clean(self):
        super().full_clean()
        for name in self.errors:                      # red outline on invalid inputs
            if name in self.fields:
                w = self.fields[name].widget
                w.attrs["class"] = (w.attrs.get("class", "") + " is-invalid").strip()


@dataclass(eq=False)
class Crud:
    model: type
    slug: str
    app: str
    title: str
    plural: str
    fields: list = None
    columns: list = None
    icon: str = "bi-circle"
    section: str = "Administration"
    search: list = field(default_factory=list)
    filters: list = field(default_factory=list)
    form_class: type = None
    hidden: bool = False
    hidden_fields: list = field(default_factory=list)
    allow_create: bool = True
    allow_edit: bool = True
    allow_delete: bool = True
    actions: list = field(default_factory=list)   # dicts: label,url_name,icon,method,when
    queryset: object = None
    select_related: list = field(default_factory=list)
    order_by: str = "-pk"
    detail_url: str = None
    kpis: object = None
    subtitle: str = ""
    sections: list = None        # [(title, [field names])] -> grouped, titled form layout
    can_manage: object = None    # extra callable(user) -> bool gating create/edit/delete
    module: str = None           # RBAC module (auto-filled from MODULE_MAP)
    guard: object = None         # callable(user, obj, action) -> bool for per-record rules
    create_page: str = None      # url_name of a full-page wizard that replaces the "New" modal
    create_query: str = ""
    choice_filters: dict = field(default_factory=dict)   # {field: callable(qs, org, instance) -> qs} narrows dropdowns
    _form: type = None

    def url(self, kind, *args):
        return reverse(f"{self.app}:{self.slug}_{kind}", args=args)


def register(cfg):
    cfg.module = cfg.module or MODULE_MAP.get((cfg.app, cfg.slug))
    REGISTRY.append(cfg)
    return cfg


# ------------------------------------------------------------------ rendering
def header(model, name):
    try:
        return model._meta.get_field(name).verbose_name.title()
    except FieldDoesNotExist:
        attr = getattr(model, name, None)
        label = getattr(getattr(attr, "fget", None), "short_description", None)
        return label or name.replace("_", " ").title()


def badge(raw, label):
    color = BADGE_LOOKUP.get(str(raw), "secondary")
    return format_html('<span class="badge badge-soft bg-{}-subtle text-{}-emphasis">{}</span>', color, color, label)


def render_cell(obj, name):
    try:
        f = obj._meta.get_field(name)
    except FieldDoesNotExist:
        f = None
    val = getattr(obj, name, "")
    if callable(val):
        val = val()
    if f is not None and f.choices:
        return badge(val, getattr(obj, f"get_{name}_display")())
    if f is not None and f.get_internal_type() == "ImageField":
        if val:
            return format_html('<img src="{}" class="thumb" alt="">', val.url)
        return format_html('<span class="thumb thumb-emoji">{}</span>', getattr(obj, "emoji", "") or "—")
    if f is not None and f.get_internal_type() == "BooleanField":
        return mark_safe('<i class="bi bi-check-circle-fill text-success"></i>' if val
                         else '<i class="bi bi-dash-circle text-muted"></i>')
    if val is None or val == "":
        return mark_safe('<span class="text-muted">—</span>')
    if name in BADGE_FIELDS and isinstance(val, str):
        return badge(val, val.replace("_", " ").title())
    if isinstance(val, bool):
        return mark_safe('<i class="bi bi-check-circle-fill text-success"></i>' if val
                         else '<i class="bi bi-dash-circle text-muted"></i>')
    if isinstance(val, (Decimal, float)):
        if name == "ai_noshow_risk" or name.endswith("_pct") or name.endswith("_risk"):
            pct = float(val) * 100 if float(val) <= 1 else float(val)
            color = "danger" if pct >= 60 else "warning" if pct >= 30 else "success"
            return format_html('<div class="risk-bar" title="{}%"><span class="bg-{}" style="width:{}%"></span></div>'
                               '<small class="text-muted">{}%</small>', round(pct), color, round(pct), round(pct))
        return f"{val:,.2f}"
    if hasattr(val, "hour") and hasattr(val, "year"):
        return timezone.localtime(val).strftime("%d %b %Y, %H:%M") if timezone.is_aware(val) else val.strftime("%d %b %Y, %H:%M")
    if hasattr(val, "year"):
        return val.strftime("%d %b %Y")
    if hasattr(val, "hour"):
        return val.strftime("%H:%M")
    s = str(val)
    return s if len(s) < 70 else s[:67] + "…"


def get_qs(cfg, request):
    qs = cfg.queryset(request) if cfg.queryset else cfg.model.objects.filter(organization=request.org)
    return qs.select_related(*cfg.select_related) if cfg.select_related else qs


def get_form_class(cfg):
    if cfg.form_class:
        return cfg.form_class
    if not cfg._form:
        cfg._form = modelform_factory(cfg.model, form=TenantModelForm, fields=cfg.fields)
    return cfg._form


def page_size(request):
    from django.conf import settings
    try:
        n = int(request.GET.get("per", settings.PAGE_SIZE))
    except (TypeError, ValueError):
        n = settings.PAGE_SIZE
    return n if n in settings.PAGE_SIZE_CHOICES else settings.PAGE_SIZE


def apply_choice_filters(cfg, form, request, instance):
    for name, fn in cfg.choice_filters.items():
        if name in form.fields:
            form.fields[name].queryset = fn(form.fields[name].queryset, request.org, instance)


def _may(cfg, request):
    if cfg.module and not can(request.user, cfg.module, "manage"):
        return False
    return not cfg.can_manage or cfg.can_manage(request.user)


def _ok_obj(cfg, request, obj, action):
    return not cfg.guard or cfg.guard(request.user, obj, action)


def make_groups(cfg, form):
    vis = {n: form[n] for n, f in form.fields.items() if not f.widget.is_hidden}
    groups, used = [], set()
    for title, names in cfg.sections or []:
        fs = [vis[n] for n in names if n in vis]
        if fs:
            groups.append({"title": title, "fields": fs})
            used.update(n for n in names if n in vis)
    rest = [b for n, b in vis.items() if n not in used]
    if rest:
        groups.append({"title": "More details" if groups else "", "fields": rest})
    return groups


def build_rows(cfg, objs, request):
    rows = []
    for o in objs:
        acts = []
        for a in cfg.actions:
            if a.get("when") and not a["when"](o):
                continue
            if a.get("method", "post") != "get" and not _may(cfg, request):
                continue
            acts.append({"url": reverse(f"{cfg.app}:{a['url_name']}", args=[o.pk]), "label": a["label"],
                         "icon": a.get("icon", "bi-lightning"), "method": a.get("method", "post"),
                         "color": a.get("color", "primary"), "same_tab": a.get("same_tab", False)})
        cells = [render_cell(o, c) for c in cfg.columns]
        rows.append({
            "obj": o, "cells": cells, "actions": acts,
            "detail": reverse(f"{cfg.app}:{cfg.detail_url}", args=[o.pk]) if cfg.detail_url else None,
            "edit": cfg.url("edit", o.pk) if cfg.allow_edit and _may(cfg, request) and _ok_obj(cfg, request, o, "edit") else None,
            "delete": cfg.url("delete", o.pk) if cfg.allow_delete and request.user.can_delete and _may(cfg, request) and _ok_obj(cfg, request, o, "delete") else None,
        })
    return rows


def inline(request, cfg, qs, params=None):
    """Compact child-table (invoice lines, event tasks…) with modal add/edit/delete."""
    q = ("?" + urlencode(params)) if params else ""
    return {"cfg": cfg, "headers": [header(cfg.model, c) for c in cfg.columns],
            "rows": build_rows(cfg, list(qs), request),
            "add_url": (cfg.url("create") + q) if cfg.allow_create and _may(cfg, request) else None}


def filter_defs(cfg, request):
    out = []
    for name in cfg.filters:
        f = cfg.model._meta.get_field(name)
        if f.choices:
            opts = [(k, v) for k, v in f.choices]
        elif f.get_internal_type() == "BooleanField":
            opts = [("True", "Yes"), ("False", "No")]
        elif f.related_model is None:                      # plain text field (e.g. email kind): offer the values in use
            opts = [(v, v) for v in cfg.model.objects.filter(organization=request.org).order_by(name).values_list(name, flat=True).distinct() if v]
        else:
            rel = f.related_model.objects.all()
            if any(x.name == "organization" for x in f.related_model._meta.fields):
                rel = rel.filter(organization=request.org)
            opts = [(o.pk, str(o)) for o in rel[:100]]
        out.append({"name": name, "label": f.verbose_name.title(), "options": opts,
                    "selected": request.GET.get(name, "")})
    return out


# ---------------------------------------------------------------------- views
def list_view(request, cfg):
    if cfg.module and not can(request.user, cfg.module, "view"):
        return deny(request)
    qs = get_qs(cfg, request)
    kpis = cfg.kpis(request, get_qs(cfg, request)) if cfg.kpis else [kpi("Total " + cfg.plural, qs.count(), cfg.icon)]
    q = request.GET.get("q", "").strip()
    if q and cfg.search:
        cond = Q()
        for f in cfg.search:
            cond |= Q(**{f + "__icontains": q})
        qs = qs.filter(cond)
    for f in cfg.filters:
        if request.GET.get(f):
            qs = qs.filter(**{f: request.GET[f]})
    qs = qs.order_by(cfg.order_by)
    if request.GET.get("export") == "csv":
        resp = HttpResponse(content_type="text/csv")
        resp["Content-Disposition"] = f'attachment; filename="{cfg.slug}.csv"'
        w = csv.writer(resp)
        w.writerow([header(cfg.model, c) for c in cfg.columns])
        for o in qs[:5000]:
            w.writerow([str(getattr(o, c)() if callable(getattr(o, c, None)) else getattr(o, c, "")) for c in cfg.columns])
        return resp
    page = Paginator(qs, page_size(request)).get_page(request.GET.get("page"))
    params = {k: v for k, v in request.GET.items() if k != "page" and v}
    ctx = {"cfg": cfg, "page": page, "headers": [header(cfg.model, c) for c in cfg.columns],
           "rows": build_rows(cfg, page.object_list, request), "kpis": kpis, "filters": filter_defs(cfg, request),
           "q": q, "qs_params": urlencode(params), "qs_noper": urlencode({k: v for k, v in params.items() if k != "per"}), "per": page.paginator.per_page, "can_create": cfg.allow_create and _may(cfg, request),
           "create_url": (reverse(f"{cfg.app}:{cfg.create_page}") + ("?" + cfg.create_query if cfg.create_query else "") if cfg.create_page else cfg.url("create")) if cfg.allow_create and _may(cfg, request) else None,
           "create_is_page": bool(cfg.create_page),
           "export_url": "?" + urlencode({**params, "export": "csv"})}
    tpl = "crud/_table.html" if request.headers.get("x-requested-with") == "XMLHttpRequest" else "crud/list.html"
    return render(request, tpl, ctx)


def form_view(request, cfg, pk=None):
    if not request.org:
        return HttpResponseForbidden("No organization is attached to this account.")
    instance = get_object_or_404(get_qs(cfg, request), pk=pk) if pk else None
    if (instance and not cfg.allow_edit) or (not instance and not cfg.allow_create) or not _may(cfg, request):
        return deny(request, "Your role can view this but not change it.")
    if instance and not _ok_obj(cfg, request, instance, "edit"):
        return deny(request, "You can't modify this record.")
    Form = get_form_class(cfg)
    status = 200
    if request.method == "POST":
        form = Form(request.POST, request.FILES, instance=instance, request=request)
        apply_choice_filters(cfg, form, request, instance)
        if form.is_valid():
            obj = form.save(commit=False)
            if instance is None and hasattr(obj, "organization_id"):
                obj.organization = request.org
            obj.save()
            form.save_m2m()
            return JsonResponse({"ok": True, "message": f"{cfg.title} saved successfully."})
        status = 422
    else:
        initial = {k: v for k, v in request.GET.items() if k in Form.base_fields}
        form = Form(instance=instance, initial=initial, request=request)
        apply_choice_filters(cfg, form, request, instance)
    for h in cfg.hidden_fields:
        if h in form.fields and (request.GET.get(h) or instance):
            form.fields[h].widget = forms.HiddenInput()
    return render(request, "crud/_form.html", {"form": form, "cfg": cfg, "instance": instance, "groups": make_groups(cfg, form),
                                               "action": request.get_full_path()}, status=status)


def delete_view(request, cfg, pk):
    obj = get_object_or_404(get_qs(cfg, request), pk=pk)
    if not (cfg.allow_delete and request.user.can_delete and _may(cfg, request) and _ok_obj(cfg, request, obj, "delete")):
        return JsonResponse({"ok": False, "message": "You do not have permission to delete this."}, status=403)
    if request.method == "POST":
        try:
            obj.delete()
        except ProtectedError:
            return JsonResponse({"ok": False, "message": "This record is in use and cannot be deleted."}, status=409)
        return JsonResponse({"ok": True, "message": f"{cfg.title} deleted."})
    return render(request, "crud/_confirm.html", {"cfg": cfg, "obj": obj, "action": request.path})


def crud_urls(cfgs):
    urls = []
    for cfg in cfgs:
        s = cfg.slug.replace("_", "-")
        urls += [
            path(f"{s}/", login_required(lambda r, c=cfg: list_view(r, c)), name=f"{cfg.slug}_list"),
            path(f"{s}/new/", login_required(lambda r, c=cfg: form_view(r, c)), name=f"{cfg.slug}_create"),
            path(f"{s}/<int:pk>/edit/", login_required(lambda r, pk, c=cfg: form_view(r, c, pk)), name=f"{cfg.slug}_edit"),
            path(f"{s}/<int:pk>/delete/", login_required(lambda r, pk, c=cfg: delete_view(r, c, pk)), name=f"{cfg.slug}_delete"),
        ]
    return urls


def ok(message, **extra):
    from .i18n import tr
    return JsonResponse({"ok": True, "message": tr(message), **extra})


def fail(message, status=400):
    from .i18n import tr
    return JsonResponse({"ok": False, "message": tr(message)}, status=status)
