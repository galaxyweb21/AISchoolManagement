import json
from datetime import date

from django.conf import settings
from django.http import JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import can, require
from core.crud import fail, ok

from . import concierge, forecasting, insights, nlp, operations, planner
from .access import allowed_categories
from .models import AIInsight


@require("ai_center", "view")
def command_center(request):
    org = request.org
    qs = AIInsight.objects.filter(organization=org, category__in=allowed_categories(request.user))
    sev = {s: qs.filter(severity=s).count() for s in ("critical", "warning", "success", "info")}
    items = list(qs[:40])
    qs.filter(is_read=False).update(is_read=True)      # opening the command center marks what you can see as seen
    tools = [(m, t) for m, t in (("ai_revenue", "revenue"), ("ai_ops", "operations"), ("ai_guest", "sentiment"), ("ai_events", "planner"))]
    return render(request, "ai_engine/command_center.html", {"insights": items, "sev": sev, "briefing": concierge.briefing(org, request.user),
                                                             "llm": bool(settings.GROQ_API_KEY), "can_run": can(request.user, "ai_center", "manage")})


@require("ai_center", "manage")
@require_POST
def run_analysis(request):
    n = insights.run_all(request.org)
    from audit.models import AuditLog
    AuditLog.objects.create(organization=request.org, user=request.user, action="ai", model="AIInsight", object_repr=f"Analysis run: {n} insights")
    return ok(f"AI analysis complete – {n} insights generated.", reload=True)


@require("ai_revenue", "view")
def revenue(request):
    from hospitality.models import Reservation
    from hotels.models import RoomType
    org = request.org
    rts = list(RoomType.objects.filter(organization=org).select_related("hotel"))
    rt = next((r for r in rts if str(r.pk) == request.GET.get("room_type")), rts[0] if rts else None)
    fc = forecasting.forecast_occupancy(org, 30)
    pricing = forecasting.pricing_recommendations(org, rt, 14) if rt else []
    risky = Reservation.objects.filter(organization=org, status__in=("pending", "confirmed"), check_in__gte=date.today()).select_related("guest", "room_type").order_by("-ai_noshow_risk")[:8]
    chart = {"labels": [f["date"].strftime("%d %b") for f in fc], "otb": [f["otb"] for f in fc], "forecast": [f["forecast"] for f in fc],
             "low": [f["low"] for f in fc], "high": [f["high"] for f in fc],
             "plabels": [p["date"].strftime("%d %b") for p in pricing], "base": [float(p["base"]) for p in pricing], "rec": [float(p["recommended"]) for p in pricing]}
    segs = operations.guest_segments(org)
    mix = {}
    for s in segs:
        mix[s["segment"]] = mix.get(s["segment"], 0) + 1
    return render(request, "ai_engine/revenue.html", {"fc": fc[:14], "pricing": pricing, "room_types": rts, "rt": rt, "risky": risky, "segments": segs[:8],
                                                      "chart": chart, "seg_chart": {"labels": list(mix), "data": list(mix.values())},
                                                      "avg_fc": round(sum(f["forecast"] for f in fc) / len(fc), 1) if fc else 0})


@require("ai_ops", "view")
def operations_view(request):
    org, u = request.org, request.user
    ctx = {"show_hk": can(u, "housekeeping"), "show_stock": can(u, "inventory"), "show_menu": can(u, "restaurant"), "show_anom": can(u, "billing"),
           "can_dispatch": can(u, "ai_ops", "manage") and can(u, "housekeeping", "manage")}
    ctx["hk"] = operations.housekeeping_plan(org) if ctx["show_hk"] else {"rows": [], "workload": [], "total_minutes": 0}
    ctx["stock"] = operations.inventory_insights(org)[:12] if ctx["show_stock"] else []
    ctx["menu"] = operations.menu_engineering(org) if ctx["show_menu"] else []
    ctx["anomalies"] = operations.anomalies(org) if ctx["show_anom"] else []
    return render(request, "ai_engine/operations.html", ctx)


@require("ai_ops", "manage")
@require_POST
def apply_housekeeping(request):
    if not can(request.user, "housekeeping", "manage"):
        return JsonResponse({"ok": False, "message": "You also need Housekeeping management access to dispatch tasks."}, status=403)
    plan = operations.housekeeping_plan(request.org, apply=True)
    return ok(f"Dispatched {len(plan['rows'])} tasks across {len(plan['workload'])} attendants.", reload=True)


@require("ai_guest", "view")
def sentiment(request):
    from hospitality.models import Feedback
    org = request.org
    qs = Feedback.objects.filter(organization=org).select_related("guest")
    counts = {l: qs.filter(sentiment_label=l).count() for l in ("positive", "neutral", "negative")}
    topics = nlp.topic_summary(qs)
    recent = []
    for f in qs[:10]:
        recent.append({"f": f, "reply": nlp.draft_reply(f.sentiment_label or "neutral", [t for t in f.topics.split(", ") if t], f.guest.first_name if f.guest else "Guest")})
    return render(request, "ai_engine/sentiment.html", {"counts": counts, "topics": topics, "recent": recent, "can_rerun": can(request.user, "ai_guest", "manage"),
                                                        "chart": {"labels": list(counts), "data": list(counts.values()),
                                                                             "tl": [t["topic"].title() for t in topics], "td": [t["avg"] for t in topics]},
                                                        "avg": round(sum(f.sentiment_score for f in qs) / qs.count(), 2) if qs.count() else 0})


@require("ai_guest", "view")
@require_POST
def analyze_text(request):
    r = nlp.analyze(request.POST.get("text", ""))
    return JsonResponse({"ok": True, **r, "reply": nlp.draft_reply(r["label"], r["topics"])})


@require("ai_guest", "manage")
@require_POST
def reanalyze(request):
    from hospitality.models import Feedback
    n = 0
    for f in Feedback.objects.filter(organization=request.org):
        f.save()
        n += 1
    return ok(f"Re-analysed {n} reviews.", reload=True)


@require("ai_events", "view")
def event_planner(request):
    from event.models import Event
    today = timezone.localdate()
    events = list(Event.objects.filter(organization=request.org).exclude(status="cancelled").select_related("venue").order_by("start"))
    upcoming = [e for e in events if e.status != "completed" and e.end.date() >= today]
    past = [e for e in events if e not in upcoming]
    wanted = request.GET.get("event", "")
    ev = next((e for e in events if str(e.pk) == wanted), None) or (upcoming or past or [None])[0]
    return render(request, "ai_engine/event_planner.html", {
        "upcoming": upcoming, "past": past, "has_events": bool(events), "ev": ev,
        "plan": planner.plan_event(ev) if ev else None})


@require("ai_center", "view")
@require_POST
def chat(request):
    try:
        body = json.loads(request.body)
    except ValueError:
        return fail("Bad request")
    q = (body.get("message") or "").strip()[:500]
    if not q or not request.org:
        return fail("Ask me something.")
    hist = [m for m in body.get("history", []) if m.get("role") in ("user", "assistant") and isinstance(m.get("content"), str)]
    return JsonResponse({"ok": True, "answer": concierge.answer(request.org, q, hist, request.user)})
