"""Event intelligence: attendance forecast, budget model, staffing, venue fit, risk and auto checklists."""
import math
from datetime import timedelta

from django.utils import timezone

PROFILES = {
    "conference": {"show": .78, "per_head": 85, "staff_ratio": 25, "tasks": [
        ("Confirm venue & AV requirements", 60), ("Open registration & ticketing", 50), ("Finalise speakers & agenda", 35),
        ("Book catering & coffee breaks", 30), ("Print badges & signage", 7), ("Technical rehearsal", 2)]},
    "wedding": {"show": .85, "per_head": 160, "staff_ratio": 12, "tasks": [
        ("Sign contract & collect deposit", 90), ("Menu tasting", 45), ("Décor & floral mock-up", 30),
        ("Confirm final guest list & seating", 10), ("Rehearsal walk-through", 2)]},
    "corporate": {"show": .82, "per_head": 70, "staff_ratio": 20, "tasks": [
        ("Confirm brief & objectives", 30), ("Book catering", 21), ("AV & branding setup", 5), ("Send joining instructions", 4)]},
    "concert": {"show": .72, "per_head": 40, "staff_ratio": 40, "tasks": [
        ("Secure licences & security plan", 60), ("Stage, sound & lighting contract", 40), ("Ticket sales launch", 45),
        ("Crowd-control briefing", 3), ("Sound check", 1)]},
    "birthday": {"show": .8, "per_head": 60, "staff_ratio": 15, "tasks": [
        ("Confirm menu & cake", 14), ("Décor setup plan", 7), ("Final headcount", 3)]},
    "exhibition": {"show": .65, "per_head": 30, "staff_ratio": 35, "tasks": [
        ("Exhibitor onboarding", 45), ("Floor plan & booth allocation", 30), ("Power & Wi-Fi provisioning", 7), ("Move-in schedule", 3)]},
    "gala": {"show": .88, "per_head": 140, "staff_ratio": 10, "tasks": [
        ("Menu & wine pairing", 30), ("Entertainment booking", 45), ("Seating plan", 7), ("Run-of-show rehearsal", 1)]},
    "other": {"show": .75, "per_head": 60, "staff_ratio": 20, "tasks": [("Confirm requirements", 14), ("Final walkthrough", 2)]},
}


def plan_event(event):
    p = PROFILES.get(event.event_type, PROFILES["other"])
    att = list(event.attendees.all())
    rate = p["show"]
    if len(att) >= 5:                                  # blend benchmark with live RSVP signal
        conf = sum(a.rsvp == "confirmed" for a in att) / len(att)
        dec = sum(a.rsvp == "declined" for a in att) / len(att)
        rate = 0.5 * p["show"] + 0.5 * min(1, conf + (1 - conf - dec) * 0.55)
    forecast = round(event.expected_guests * rate)
    est_budget = round(forecast * p["per_head"] * 1.12 + (float(event.venue.daily_rate) if event.venue else 0))
    staff = max(2, math.ceil(forecast / p["staff_ratio"]))
    util = forecast / event.venue.capacity if event.venue and event.venue.capacity else None
    flags, risk = [], 0
    if util is not None:
        if util > 0.95: flags.append("Venue nearly full – fire-safety and comfort risk."); risk += 25
        elif util < 0.35: flags.append("Venue is very large for this crowd – consider a smaller room."); risk += 8
    if event.budget and est_budget > float(event.budget):
        gap = est_budget - float(event.budget)
        flags.append(f"Estimated cost exceeds budget by GH₵{gap:,.0f}."); risk += min(30, 10 + gap / max(float(event.budget), 1) * 40)
    if event.vendor_cost and event.budget and float(event.vendor_cost) > float(event.budget) * 0.85:
        flags.append("Vendor commitments already use >85% of the budget."); risk += 15
    days_left = (event.start - timezone.now()).days
    open_tasks = event.tasks.exclude(status="done").count()
    if 0 <= days_left <= 14 and open_tasks > 4:
        flags.append(f"{open_tasks} tasks still open with {days_left} days to go."); risk += 20
    if not event.deposit and event.status == "confirmed":
        flags.append("Confirmed without a deposit."); risk += 12
    risk = min(100, round(risk))
    return {"forecast_attendance": forecast, "show_rate": round(rate * 100), "est_budget": est_budget,
            "staff_needed": staff, "utilisation": round(util * 100) if util is not None else None,
            "risk": risk, "risk_label": "High" if risk >= 55 else "Medium" if risk >= 25 else "Low",
            "flags": flags or ["No major risks detected."], "days_left": days_left,
            "suggested_tasks": [(t, (event.start - timedelta(days=d)).date()) for t, d in p["tasks"]]}


def generate_checklist(event):
    from event.models import EventTask
    if event.tasks.exists():
        return 0
    plan = plan_event(event)
    for title, due in plan["suggested_tasks"]:
        EventTask.objects.create(organization=event.organization, event=event, title=title, due_date=due,
                                 priority="high" if (due - timezone.now().date()).days < 7 else "normal")
    return len(plan["suggested_tasks"])
