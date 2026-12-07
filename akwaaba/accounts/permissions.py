"""Role-based access control.

Every screen belongs to a *module*. Each role has a level per module:
  none (0) – hidden everywhere · view (1) – read only · manage (2) – create / edit / run actions
Deleting additionally requires the Administrator or General Manager role.
Administrators always have full access. Admins can customise the matrix per organization
(stored in `RolePermission`); anything not overridden falls back to DEFAULTS below.
"""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render

LEVELS = {"none": 0, "view": 1, "manage": 2}
LEVEL_NAMES = {0: "none", 1: "view", 2: "manage"}
ROLE_ORDER = ["admin", "manager", "front_desk", "housekeeping", "restaurant", "finance", "events"]

ROLE_INFO = {
    "admin": ("Administrator", "Full control of every module, staff accounts, roles and settings.", "bi-shield-lock-fill"),
    "manager": ("General Manager", "Runs daily operations: manages hotel, events, F&B, staff (not admins); read access to finance, reports and AI.", "bi-briefcase-fill"),
    "front_desk": ("Front Desk", "Reservations, guests, check-in/out, laundry, invoices and payments; views rooms, events and guest insights.", "bi-person-workspace"),
    "housekeeping": ("Housekeeping", "Cleaning tasks, maintenance, laundry and linen/amenity stock; views room status.", "bi-stars"),
    "restaurant": ("Restaurant / F&B", "POS orders, menu, tables and food stock; views in-house guests, events and reports for F&B.", "bi-cup-hot-fill"),
    "finance": ("Finance", "Invoices, payments, reports and the audit trail; read-only visibility of operations.", "bi-cash-coin"),
    "events": ("Events Coordinator", "Events, venues, tasks, vendors and the AI event planner; views menus and event reports.", "bi-calendar-event-fill"),
}

# key, label, group, description, max level (1 = read-only module)
MODULES = [
    ("front_office", "Front office", "Front of house", "Reservations, guests, check-in/out, guest requests, feedback", 2),
    ("rooms", "Rooms & property", "Front of house", "Hotels, room types and live room status", 2),
    ("housekeeping", "Housekeeping & maintenance", "Front of house", "Cleaning tasks, maintenance requests", 2),
    ("laundry", "Laundry", "Front of house", "Guest and house laundry orders, price list", 2),
    ("events", "Events", "Hospitality", "Events, venues, tasks, vendors, RSVPs", 2),
    ("restaurant", "Restaurant & POS", "Hospitality", "Orders, menu, tables, billing to room", 2),
    ("inventory", "Inventory", "Hospitality", "Stock, movements, suppliers", 2),
    ("billing", "Invoices & payments", "Finance", "Invoices, payments, Paystack, PDF", 2),
    ("reports", "Reports", "Finance", "Analytics hub (each report also needs its own module)", 1),
    ("ai_center", "AI command center & concierge", "AI", "Insights feed and chat assistant (manage = run analysis)", 2),
    ("ai_revenue", "AI · Revenue intelligence", "AI", "Forecast, dynamic pricing, no-show risk, guest value", 2),
    ("ai_ops", "AI · Operations", "AI", "Housekeeping dispatch, stock, menu engineering, anomalies", 2),
    ("ai_guest", "AI · Guest sentiment", "AI", "Review analysis and reply drafts", 2),
    ("ai_events", "AI · Event planner", "AI", "Attendance, budget, staffing and risk", 2),
    ("staff", "Staff & roles", "Administration", "Create staff, reset passwords, view role matrix", 2),
    ("organization", "Organization settings", "Administration", "Company profile, tax, departments", 2),
    ("audit", "Audit trail", "Administration", "Who did what and when", 1),
]
MODULE_KEYS = [m[0] for m in MODULES]
MODULE_MAX = {m[0]: m[4] for m in MODULES}

# columns follow ROLE_ORDER: admin manager front_desk housekeeping restaurant finance events   (M manage · V view · - none)
_TABLE = """
front_office MMM-VV-
rooms        MMVVV--
housekeeping MMMM---
laundry      MMMM-V-
events       MMV-VVM
restaurant   MMV-MVV
inventory    MM-MMV-
billing      MMM--M-
reports      VV--VVV
ai_center    MMVVVVV
ai_revenue   MM---V-
ai_ops       MM-VVV-
ai_guest     MMV----
ai_events    MM----M
staff        MM-----
organization MV-----
audit        VV---V-
"""
DEFAULTS = {r: {} for r in ROLE_ORDER}
for line in _TABLE.strip().splitlines():
    key, letters = line.split()
    for role, ch in zip(ROLE_ORDER, letters):
        DEFAULTS[role][key] = {"M": 2, "V": 1, "-": 0}[ch]


def levels_for(user):
    """{module: 0|1|2} for this user (memoised on the user object for the request)."""
    cached = getattr(user, "_rbac_levels", None)
    if cached is not None:
        return cached
    if not getattr(user, "is_authenticated", False):
        out = {m: 0 for m in MODULE_KEYS}
    elif user.is_superuser or user.role == "admin":
        out = dict(MODULE_MAX)
    else:
        out = {m: min(DEFAULTS.get(user.role, {}).get(m, 0), MODULE_MAX[m]) for m in MODULE_KEYS}
        if user.organization_id:
            from .models import RolePermission
            for o in RolePermission.objects.filter(organization_id=user.organization_id, role=user.role):
                if o.module in MODULE_MAX:
                    out[o.module] = min(LEVELS.get(o.level, 0), MODULE_MAX[o.module])
    try:
        user._rbac_levels = out
    except AttributeError:
        pass
    return out


def can(user, module, need="view"):
    return levels_for(user).get(module, 0) >= LEVELS[need]


def deny(request, message="Your role doesn't have access to this."):
    if request.headers.get("x-requested-with") == "XMLHttpRequest" or request.method != "GET":
        from core.i18n import tr
        return JsonResponse({"ok": False, "message": tr(message)}, status=403)
    return render(request, "403.html", {"message": message}, status=403)


def require(module, need="view"):
    def deco(fn):
        @login_required
        @wraps(fn)
        def wrapper(request, *a, **k):
            if not can(request.user, module, need):
                return deny(request)
            return fn(request, *a, **k)
        return wrapper
    return deco


def link_if(user, module, url):
    """Redirect payload only when the user may open the target page."""
    return {"redirect": url} if can(user, module) else {"reload": True}
