from django.urls import reverse

from accounts.permissions import ROLE_INFO, levels_for

from .crud import REGISTRY

SECTION_ORDER = ["Front Office", "Rooms & Property", "Housekeeping & Laundry", "Events", "Food & Beverage",
                 "Inventory", "Finance", "Administration"]
AI_LINKS = [("ai_center", "Command Center", "bi-cpu", "ai_engine:command_center", True),
            ("ai_revenue", "Revenue Intelligence", "bi-graph-up-arrow", "ai_engine:revenue", False),
            ("ai_ops", "Operations AI", "bi-diagram-2", "ai_engine:operations", False),
            ("ai_guest", "Guest Sentiment", "bi-emoji-smile", "ai_engine:sentiment", False),
            ("ai_events", "Event Planner AI", "bi-magic", "ai_engine:event_planner", False),
            ("reports", "Reports", "bi-bar-chart-line", "reports:index", False)]


def nav(request):
    user = request.user
    if not user.is_authenticated:
        return {}
    lv = levels_for(user)
    sections = {}
    for cfg in REGISTRY:
        if cfg.hidden or (cfg.module and lv.get(cfg.module, 0) < 1):
            continue
        url = reverse(f"{cfg.app}:{cfg.slug}_list")
        sections.setdefault(cfg.section, []).append({"title": cfg.plural, "icon": cfg.icon, "url": url, "active": request.path.startswith(url)})
    if any(lv.get(m, 0) >= 1 for m in ("rooms", "events", "restaurant")):
        url = reverse("pricelists:index")
        sections.setdefault("Front Office", []).append({"title": "Price Lists", "icon": "bi-tags", "url": url, "active": request.path.startswith(url)})
    if lv.get("staff", 0) >= 1:
        url = reverse("accounts:roles")
        sections.setdefault("Administration", []).append({"title": "Roles & Permissions", "icon": "bi-key", "url": url, "active": request.path.startswith(url)})
    if lv.get("organization", 0) >= 2:
        url = reverse("core:languages")
        sections.setdefault("Administration", []).append({"title": "Languages", "icon": "bi-translate", "url": url, "active": request.path.startswith(url)})
    org = getattr(request, "org", None)
    unread = 0
    if org and lv.get("ai_center", 0) >= 1:
        from ai_engine.access import allowed_categories
        from ai_engine.models import AIInsight
        unread = AIInsight.objects.filter(organization=org, is_read=False, category__in=allowed_categories(user)).count()
    nav_ai = []
    for mod, title, icon, name, exact in AI_LINKS:
        if lv.get(mod, 0) >= 1:
            url = reverse(name)
            nav_ai.append({"title": title, "icon": icon, "url": url, "active": request.path == url if exact else request.path.startswith(url),
                           "badge": unread if (mod == "ai_center" and unread) else 0})
    notif_unread = 0
    if request.user.is_authenticated and org:
        from notifications.models import Notification
        notif_unread = Notification.objects.filter(user=request.user, is_read=False).count()
    return {"notif_unread": notif_unread, "nav_sections": [(s, sections[s]) for s in SECTION_ORDER if s in sections], "nav_ai": nav_ai, "org": org, "ai_unread": unread,
            "perm": lv, "role_label": ROLE_INFO.get(user.role, (user.get_role_display(),))[0] if not user.is_superuser else "Administrator"}
