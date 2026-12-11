from django.contrib.auth import login
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.urls import reverse_lazy
from django.http import JsonResponse
from django.shortcuts import redirect, render, get_object_or_404
from django.views.decorators.http import require_POST
from django.contrib.auth.decorators import login_required

from core.crud import Crud, kpi, register

from .permissions import DEFAULTS, LEVELS, LEVEL_NAMES, MODULE_MAX, MODULES, ROLE_INFO, ROLE_ORDER, require, can
from .mfa import has_mfa
from .forms import RegisterForm, StyledPasswordChangeForm, UserForm, ProfileForm
from .models import User


def staff_actions():
    return [
        # Use the direct URL name, the CRUD system auto-namespaces it
        {"label": "View Profile", "url_name": "view_profile", "icon": "bi-person-badge", "method": "get", "color": "info"},
        {"label": "Reset 2-step", "url_name": "mfa_reset", "icon": "bi-shield-x", "color": "warning", "when": has_mfa},
    ]


def staff_kpis(request, qs):
    return [kpi("Staff accounts", qs.count(), "bi-people"), kpi("Active", qs.filter(is_active=True).count(), "bi-person-check", "success"),
            kpi("Admins & managers", qs.filter(role__in=("admin", "manager")).count(), "bi-shield-lock", "primary"),
            kpi("Housekeeping", qs.filter(role="housekeeping").count(), "bi-stars", "info"),
            kpi("Inactive", qs.filter(is_active=False).count(), "bi-person-dash", "warning")]


def staff_guard(user, obj, action):
    if action == "delete" and obj.pk == user.pk:
        return False                                   # nobody deletes their own account
    if user.is_superuser or user.role == "admin":
        return True
    return obj.role != "admin" and not obj.is_superuser   # managers can't touch administrators


STAFF_SECTIONS = [
    ("Identity", ["avatar", "username", "first_name", "last_name", "email", "phone"]),
    ("Access & role", ["role", "is_active", "email_notifications"]),
    ("Security", ["password1", "password2"])
]

CFGS = [register(Crud(
    model=User, slug="staff", app="accounts", title="Staff member", plural="Staff & Roles", icon="bi-people",
    section="Administration", form_class=UserForm,
    columns=["username", "first_name", "last_name", "role", "email", "is_active"],
    search=["username", "first_name", "last_name", "email"], filters=["role"], order_by="username",
    queryset=lambda r: User.objects.filter(organization=r.org),
    sections=STAFF_SECTIONS, kpis=staff_kpis, guard=staff_guard, actions=staff_actions(),
    subtitle="Create staff accounts with role-based access and strong passwords."))]


class Login(LoginView):
    template_name = "registration/login.html"
    redirect_authenticated_user = True


def sign_up(request):
    form = RegisterForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        return redirect("core:dashboard")
    return render(request, "registration/register.html", {"form": form})


class ChangePassword(LoginRequiredMixin, PasswordChangeView):
    template_name = "registration/password_change.html"
    form_class = StyledPasswordChangeForm
    success_url = reverse_lazy("core:dashboard")

    def form_valid(self, form):
        messages.success(self.request, "Your password was updated.")
        return super().form_valid(form)


def _can_edit_roles(user):
    return user.is_superuser or user.role == "admin"


@require("staff", "view")
def roles(request):
    from .models import RolePermission
    over = {(o.role, o.module): LEVELS[o.level] for o in RolePermission.objects.filter(organization=request.org)}
    counts = {r: User.objects.filter(organization=request.org, role=r, is_active=True).count() for r in ROLE_ORDER}
    groups = []
    for key, label, group, desc, mx in MODULES:
        cells = []
        for r in ROLE_ORDER:
            d = DEFAULTS[r][key] if r != "admin" else mx
            lv = over.get((r, key), d) if r != "admin" else mx
            cells.append({"role": r, "level": min(lv, mx), "name": LEVEL_NAMES[min(lv, mx)], "custom": lv != d, "locked": r == "admin"})
        if not groups or groups[-1]["name"] != group:
            groups.append({"name": group, "rows": []})
        groups[-1]["rows"].append({"key": key, "label": label, "desc": desc, "max": mx, "cells": cells})
    roles_ = [{"key": r, "label": ROLE_INFO[r][0], "desc": ROLE_INFO[r][1], "icon": ROLE_INFO[r][2], "count": counts[r]} for r in ROLE_ORDER]
    return render(request, "accounts/roles.html", {"groups": groups, "roles": roles_, "editable": _can_edit_roles(request.user),
                                                   "customised": bool(over)})


@require("staff", "manage")
@require_POST
def roles_set(request):
    from .models import RolePermission
    if not _can_edit_roles(request.user):
        return JsonResponse({"ok": False, "message": "Only an administrator can change role permissions."}, status=403)
    role, module, level = request.POST.get("role"), request.POST.get("module"), request.POST.get("level")
    if role not in ROLE_ORDER or role == "admin" or module not in MODULE_MAX or level not in LEVELS:
        return JsonResponse({"ok": False, "message": "Invalid permission change."}, status=400)
    new = min(LEVELS[level], MODULE_MAX[module])
    if new == DEFAULTS[role][module]:
        RolePermission.objects.filter(organization=request.org, role=role, module=module).delete()
    else:
        RolePermission.objects.update_or_create(organization=request.org, role=role, module=module, defaults={"level": LEVEL_NAMES[new]})
    return JsonResponse({"ok": True, "message": f"{ROLE_INFO[role][0]} → {dict((m[0], m[1]) for m in MODULES)[module]}: {LEVEL_NAMES[new]}", "level": new})


@require("staff", "manage")
@require_POST
def roles_reset(request):
    from .models import RolePermission
    if not _can_edit_roles(request.user):
        return JsonResponse({"ok": False, "message": "Only an administrator can reset permissions."}, status=403)
    RolePermission.objects.filter(organization=request.org).delete()
    return JsonResponse({"ok": True, "message": "Role permissions restored to defaults.", "reload": True})


@login_required
def view_profile(request, pk):
    """Admin view to see a staff member's profile."""
    if not can(request.user, "staff", "view"):
        return redirect("core:dashboard")
    profile_user = get_object_or_404(User, pk=pk, organization=request.org)
    return render(request, "accounts/view_profile.html", {"profile_user": profile_user})


@login_required
def my_profile(request):
    """Staff view to see and edit their own profile."""
    if request.method == "POST":
        form = ProfileForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Your profile has been updated.")
            return redirect("accounts:my_profile")
    else:
        form = ProfileForm(instance=request.user)

    return render(request, "accounts/my_profile.html", {"form": form})