"""Deterministic, school-scoped management action review intelligence.

This service is deliberately read-only: it never changes action status, sends
notifications, or creates audit events during a dashboard/Copilot read.
"""
from datetime import timedelta

from django.db.models import F
from django.utils import timezone


ACTIVE_STATUSES = ("PENDING", "IN_PROGRESS", "BLOCKED")


class ManagementActionIntelligence:
    """Build review metrics and escalation queues from an already-scoped queryset."""

    @staticmethod
    def escalation_level(days_overdue):
        days = max(int(days_overdue or 0), 0)
        if days >= 15:
            return "URGENT", "Urgent management escalation"
        if days >= 8:
            return "MANAGER_REVIEW", "Manager review required"
        return "FOLLOW_UP", "Routine follow-up"

    @classmethod
    def build(cls, actions, today=None, limit=8):
        today = today or timezone.localdate()
        active = actions.filter(status__in=ACTIVE_STATUSES)
        completed = actions.filter(status="COMPLETED")
        overdue_qs = active.filter(due_date__lt=today).select_related("assigned_to")
        review_due_qs = active.filter(review_date__lte=today).select_related("assigned_to")

        overdue_items = []
        for action in overdue_qs.order_by("due_date", "-updated_at")[:limit]:
            days = (today - action.due_date).days
            level, label = cls.escalation_level(days)
            overdue_items.append({
                "action": action,
                "days_overdue": days,
                "escalation_level": level,
                "escalation_label": label,
            })

        review_due_items = list(review_due_qs.order_by("review_date", "-priority")[:limit])
        completed_recent = completed.filter(completed_at__date__gte=today - timedelta(days=30)).count()
        completed_with_measure = completed.exclude(success_measure__exact="").count()
        completed_total = completed.count()
        completed_with_due = completed.filter(due_date__isnull=False)
        on_time_eligible = completed_with_due.filter(completed_at__isnull=False).count()
        on_time_completed = completed_with_due.filter(
            completed_at__isnull=False,
            completed_at__date__lte=F("due_date"),
        ).count()

        metrics = {
            "total": actions.count(),
            "open": active.count(),
            "pending": active.filter(status="PENDING").count(),
            "in_progress": active.filter(status="IN_PROGRESS").count(),
            "blocked": active.filter(status="BLOCKED").count(),
            "overdue": overdue_qs.count(),
            "review_due": review_due_qs.count(),
            "unassigned": active.filter(assigned_to__isnull=True).count(),
            "missing_due_date": active.filter(due_date__isnull=True).count(),
            "missing_success_measure": active.filter(success_measure__exact="").count(),
            "completed": completed_total,
            "completed_recent": completed_recent,
            "completed_with_measure": completed_with_measure,
            "success_measure_coverage": round((completed_with_measure / completed_total) * 100, 1) if completed_total else None,
            "on_time_completed": on_time_completed,
            "on_time_eligible": on_time_eligible,
            "on_time_rate": round((on_time_completed / on_time_eligible) * 100, 1) if on_time_eligible else None,
        }

        recommendations = []
        if metrics["overdue"]:
            recommendations.append("Review {} overdue action(s), beginning with the oldest and highest-priority items.".format(metrics["overdue"]))
        if metrics["blocked"]:
            recommendations.append("Hold a blocker review for {} blocked action(s) and record the dependency or decision needed.".format(metrics["blocked"]))
        if metrics["unassigned"]:
            recommendations.append("Assign an accountable owner to {} open action(s) that are currently unassigned.".format(metrics["unassigned"]))
        if metrics["missing_due_date"]:
            recommendations.append("Set realistic due dates for {} open action(s) to make follow-up measurable.".format(metrics["missing_due_date"]))
        if metrics["missing_success_measure"]:
            recommendations.append("Define a measurable success outcome for {} open action(s).".format(metrics["missing_success_measure"]))
        if metrics["review_due"]:
            recommendations.append("Complete the scheduled review for {} action(s) whose review date has arrived.".format(metrics["review_due"]))
        if not recommendations:
            recommendations.append("No immediate action-register control gaps were identified in the records visible to you.")

        return {
            "metrics": metrics,
            "overdue_items": overdue_items,
            "review_due_items": review_due_items,
            "recommendations": recommendations,
            "as_of": today,
        }
