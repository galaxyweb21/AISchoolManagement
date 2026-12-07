from accounts.permissions import levels_for

CATEGORY_MODULE = {"revenue": "ai_revenue", "operations": "ai_ops", "inventory": "inventory", "guest": "ai_guest",
                   "events": "ai_events", "risk": "billing"}


def allowed_categories(user):
    """Insight categories this user may see (needs the AI centre plus the category's own module)."""
    lv = levels_for(user)
    if lv.get("ai_center", 0) < 1:
        return []
    return [c for c, m in CATEGORY_MODULE.items() if lv.get(m, 0) >= 1]
