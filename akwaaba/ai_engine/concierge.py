"""AI concierge + executive briefing. Uses an LLM (Groq API) when a key is configured;
otherwise a deterministic, database-grounded assistant answers common operational questions."""
import json
import logging
from datetime import date, timedelta

import requests
from django.conf import settings
from django.db.models import F, Sum
from django.utils import timezone

log = logging.getLogger(__name__)


KEY_MODULE = {"rooms": "rooms", "occupied": "rooms", "occupancy": "rooms", "adr": "billing", "revpar": "billing",
              "arrivals": "front_office", "departures": "front_office", "in_house": "front_office", "revenue_mtd": "billing",
              "revenue_7d": "billing", "peak_day_next_7": "ai_revenue", "open_housekeeping_tasks": "housekeeping",
              "low_stock_items": "inventory", "upcoming_events": "events", "open_orders": "restaurant",
              "overdue_invoices": "billing", "negative_feedback_30d": "front_office"}
NO_ACCESS = "Your role doesn't include access to that information."


def snapshot(org, user=None):
    """Business snapshot. When a user is given, anything outside their module access is stripped out,
    so neither the rule-based answers nor the LLM prompt can leak data they couldn't open in the UI."""
    from accounts.permissions import can
    from billing.models import Invoice
    from core import metrics
    from event.models import Event
    from hospitality.models import Feedback
    from housekeeping.models import HousekeepingTask
    from inventory.models import InventoryItem
    from restaurant.models import Order
    from .forecasting import forecast_occupancy
    k, today = metrics.hotel_kpis(org), date.today()
    fc = forecast_occupancy(org, 7)
    peak = max(fc, key=lambda f: f["forecast"]) if fc else None
    s = {
        "organization": org.name, "date": today.isoformat(), **k,
        "revenue_mtd": metrics.revenue_total(org, timezone.now().replace(day=1, hour=0, minute=0)),
        "revenue_7d": metrics.revenue_total(org, timezone.now() - timedelta(days=7)),
        "peak_day_next_7": {"date": peak["date"].isoformat(), "forecast_occupancy": peak["forecast"]} if peak else None,
        "open_housekeeping_tasks": HousekeepingTask.objects.filter(organization=org).exclude(status__in=("done", "verified")).count(),
        "low_stock_items": list(InventoryItem.objects.filter(organization=org, quantity__lte=F("reorder_level")).values_list("name", flat=True)[:8]),
        "upcoming_events": [f"{e.name} ({e.start:%d %b}, {e.expected_guests} guests)" for e in
                            Event.objects.filter(organization=org, start__gte=timezone.now()).exclude(status="cancelled")[:5]],
        "open_orders": Order.objects.filter(organization=org, status__in=("open", "preparing")).count(),
        "overdue_invoices": Invoice.objects.filter(organization=org, status="overdue").count(),
        "negative_feedback_30d": Feedback.objects.filter(organization=org, sentiment_label="negative",
                                                          created_at__gte=timezone.now() - timedelta(days=30)).count(),
    }
    if user is not None:
        s = {key: v for key, v in s.items() if key not in KEY_MODULE or can(user, KEY_MODULE[key])}
    return s


def _llm(system, messages, max_tokens=600):
    """Groq chat-completions (OpenAI-compatible). Returns None when unconfigured or on any failure."""
    if not settings.GROQ_API_KEY:
        return None
    try:
        r = requests.post(f"{settings.GROQ_BASE_URL}/chat/completions", timeout=30,
                          headers={"Authorization": f"Bearer {settings.GROQ_API_KEY}", "Content-Type": "application/json"},
                          json={"model": settings.GROQ_MODEL, "max_tokens": max_tokens, "temperature": 0.3,
                                "messages": [{"role": "system", "content": system}] + messages})
        r.raise_for_status()
        return (r.json()["choices"][0]["message"]["content"] or "").strip() or None
    except Exception as exc:  # network / quota / bad key – fall back to the built-in assistant
        log.warning("Groq call failed: %s", exc)
        return None


def briefing(org, user=None):
    s = snapshot(org, user)
    text = _llm("You are the AI general-manager assistant for a hotel & events business in Ghana. Write a crisp morning briefing "
                "(max 120 words, 3 short sentences + 1 recommended action) using ONLY the fields in this JSON.",
                [{"role": "user", "content": json.dumps(s, default=str)}], 350)
    if text:
        return text
    parts = []
    if "occupancy" in s:
        parts.append(f"Good day! Occupancy is {s['occupancy']}% ({s['occupied']}/{s['rooms']} rooms).")
    if "arrivals" in s:
        parts.append(f"{s['arrivals']} arrival(s) and {s.get('departures', 0)} departure(s) expected today.")
    if s.get("peak_day_next_7"):
        parts.append(f"Demand peaks on {s['peak_day_next_7']['date']} at ~{s['peak_day_next_7']['forecast_occupancy']}% – review pricing.")
    if "revenue_mtd" in s:
        parts.append(f"Revenue this month: GH₵{s['revenue_mtd']:,.0f}.")
    if "open_housekeeping_tasks" in s:
        parts.append(f"{s['open_housekeeping_tasks']} housekeeping task(s) are open.")
    if s.get("low_stock_items"):
        parts.append(f"Low stock: {', '.join(s['low_stock_items'][:3])}.")
    if s.get("overdue_invoices"):
        parts.append(f"Action: chase {s['overdue_invoices']} overdue invoice(s).")
    return " ".join(parts) or "Welcome! Your role's dashboard widgets are on the home page."


def answer(org, question, history=None, user=None):
    s = snapshot(org, user)
    history = (history or [])[-6:]
    text = _llm("You are Akwaaba, the AI concierge for hotel & event operations staff. Answer ONLY from the JSON business "
                "snapshot; if a fact is not in it, say your role doesn't include access to it. Be concise and practical.\nSNAPSHOT: " + json.dumps(s, default=str),
                history + [{"role": "user", "content": question}])
    if text:
        return text
    q = question.lower()
    has = lambda *keys: all(k in s for k in keys)
    if any(w in q for w in ("occupan", "rooms", "full")):
        return f"Occupancy today is {s['occupancy']}% – {s['occupied']} of {s['rooms']} rooms." + (f" ADR GH₵{s['adr']:,.0f}, RevPAR GH₵{s['revpar']:,.0f}." if has("adr") else "") if has("occupancy") else NO_ACCESS
    if "arriv" in q or "check-in" in q:
        return f"{s['arrivals']} arrival(s) expected today; {s['in_house']} guests currently in house." if has("arrivals") else NO_ACCESS
    if "depart" in q or "check-out" in q:
        return f"{s['departures']} departure(s) due today." if has("departures") else NO_ACCESS
    if any(w in q for w in ("revenue", "sales", "money", "income")):
        return f"Revenue: GH₵{s['revenue_mtd']:,.0f} month-to-date and GH₵{s['revenue_7d']:,.0f} over the last 7 days." if has("revenue_mtd") else NO_ACCESS
    if any(w in q for w in ("housekeep", "clean")):
        return f"{s['open_housekeeping_tasks']} housekeeping tasks are open." if has("open_housekeeping_tasks") else NO_ACCESS
    if any(w in q for w in ("stock", "inventory", "supply")):
        if not has("low_stock_items"):
            return NO_ACCESS
        return ("Low stock: " + ", ".join(s["low_stock_items"])) if s["low_stock_items"] else "All items are above reorder level."
    if "event" in q:
        if not has("upcoming_events"):
            return NO_ACCESS
        return ("Upcoming events: " + "; ".join(s["upcoming_events"])) if s["upcoming_events"] else "No upcoming events."
    if any(w in q for w in ("feedback", "review", "complain")):
        return f"{s['negative_feedback_30d']} negative review(s) in the last 30 days." if has("negative_feedback_30d") else NO_ACCESS
    if any(w in q for w in ("price", "rate", "forecast", "demand")):
        return (f"Peak demand next week: {s['peak_day_next_7']['date']} (~{s['peak_day_next_7']['forecast_occupancy']}%)." if s.get("peak_day_next_7") else NO_ACCESS)
    if any(w in q for w in ("order", "kitchen")):
        return f"{s['open_orders']} restaurant order(s) are open." if has("open_orders") else NO_ACCESS
    return ("I can answer questions about the areas your role can access – e.g. occupancy, arrivals, revenue, housekeeping, stock, events, "
            "feedback and orders. (Add GROQ_API_KEY for open-ended answers.)")
