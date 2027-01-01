"""Deterministic execution and impact summaries for school improvement plans."""

from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from ai_engine.models import SchoolImprovementPlan


ACTIVE_STATUSES = ("APPROVED", "IN_PROGRESS", "ON_HOLD")


class SchoolImprovementExecutionService:
    STALLED_AFTER_DAYS = 30
    AT_RISK_WINDOW_DAYS = 14

    @classmethod
    def classify_plan(cls, plan, today=None):
        today = today or timezone.localdate()
        progress_entries = list(plan.progress_entries.all())
        latest = progress_entries[0] if progress_entries else None
        last_activity = latest.created_at.date() if latest else plan.updated_at.date()
        active = plan.status in ACTIVE_STATUSES
        overdue = bool(active and plan.target_date and plan.target_date < today)
        stalled = bool(
            active and plan.progress_percent < 100
            and last_activity <= today - timedelta(days=cls.STALLED_AFTER_DAYS)
        )
        due_soon = bool(
            active and plan.target_date
            and today <= plan.target_date <= today + timedelta(days=cls.AT_RISK_WINDOW_DAYS)
            and plan.progress_percent < 75
        )
        at_risk = overdue or stalled or due_soon

        impact = {
            "measurable": False,
            "change": None,
            "target_attained": None,
            "direction": "unknown",
            "label": "Not enough numeric evidence",
        }
        if plan.baseline_value is not None and plan.target_value is not None and plan.current_value is not None:
            baseline = Decimal(plan.baseline_value)
            target = Decimal(plan.target_value)
            current = Decimal(plan.current_value)
            direction = "increase" if target >= baseline else "decrease"
            attained = current >= target if direction == "increase" else current <= target
            impact.update({
                "measurable": True,
                "change": current - baseline,
                "target_attained": bool(attained),
                "direction": direction,
                "label": "Target attained" if attained else "Target not yet attained",
            })

        milestones = list(plan.milestones.all())
        milestone_overdue = sum(
            1 for item in milestones
            if item.status not in ("COMPLETED", "CANCELLED")
            and item.due_date and item.due_date < today
        )
        return {
            "overdue": overdue,
            "stalled": stalled,
            "at_risk": at_risk,
            "last_activity": last_activity,
            "days_since_update": max((today - last_activity).days, 0),
            "impact": impact,
            "milestone_count": len(milestones),
            "milestones_completed": sum(1 for item in milestones if item.status == "COMPLETED"),
            "milestones_overdue": milestone_overdue,
            "milestones": milestones,
        }

    @classmethod
    def build_dashboard(cls, plans, today=None):
        today = today or timezone.localdate()
        rows = []
        for plan in plans:
            rows.append({"plan": plan, "execution": cls.classify_plan(plan, today=today)})
        return {
            "rows": rows,
            "summary": {
                "active": sum(1 for row in rows if row["plan"].status in ACTIVE_STATUSES),
                "completed": sum(1 for row in rows if row["plan"].status == "COMPLETED"),
                "overdue": sum(1 for row in rows if row["execution"]["overdue"]),
                "stalled": sum(1 for row in rows if row["execution"]["stalled"]),
                "at_risk": sum(1 for row in rows if row["execution"]["at_risk"]),
                "milestones_overdue": sum(row["execution"]["milestones_overdue"] for row in rows),
            },
        }


    @classmethod
    def answer_copilot_question(cls, user, school, question):
        """Answer supported improvement-execution questions from authorized school data."""
        import re
        from ai_engine.services.school_improvement_planner import SchoolImprovementPlannerService

        normalized = re.sub(r"[^a-z0-9 ]+", " ", (question or "").lower())
        normalized = " ".join(normalized.split())
        triggers = (
            "improvement plan", "improvement plans", "school improvement",
            "intervention plan", "intervention plans", "unmet improvement target",
            "improvement target", "management attention",
        )
        intervention_results_question = (
            "intervention" in normalized
            and any(term in normalized for term in ("measurable", "results", "target", "overdue"))
        )
        if not any(term in normalized for term in triggers) and not intervention_results_question:
            return None

        if not school or not SchoolImprovementPlannerService.can_access(user):
            return {
                "answer": "You do not have permission to view school improvement execution information.",
                "mode": "permission_denied",
                "sources": ["school_improvement_plans"],
            }

        domains = SchoolImprovementPlannerService.allowed_domains(user)
        plans = list(
            SchoolImprovementPlan.objects.filter(
                school=school, domain__in=domains
            ).select_related("owner").prefetch_related("progress_entries", "milestones")
        )
        today = timezone.localdate()
        dashboard = cls.build_dashboard(plans, today=today)
        rows = dashboard["rows"]
        q = normalized
        if "overdue" in q:
            selected = [row for row in rows if row["execution"]["overdue"]]
            heading = "Overdue improvement plans"
        elif "stalled" in q:
            selected = [row for row in rows if row["execution"]["stalled"]]
            heading = "Stalled improvement plans"
        elif "produced measurable" in q or "measurable results" in q:
            selected = [
                row for row in rows
                if row["plan"].status in ACTIVE_STATUSES + ("COMPLETED",)
                and row["execution"]["impact"]["measurable"]
            ]
            heading = "Plans with measurable baseline-to-current results"
        elif "target" in q:
            selected = [
                row for row in rows
                if row["plan"].status in ACTIVE_STATUSES + ("COMPLETED",)
                and row["execution"]["impact"]["measurable"]
                and not row["execution"]["impact"]["target_attained"]
            ]
            heading = "Improvement targets not yet attained"
        elif "department" in q or "management attention" in q or "at risk" in q:
            selected = [row for row in rows if row["execution"]["at_risk"]]
            heading = "Improvement areas needing management attention"
        else:
            selected = [
                row for row in rows
                if row["plan"].status in ACTIVE_STATUSES
            ]
            heading = "Active school improvement plans"

        if not selected:
            return {
                "answer": "{}: no matching plans were found in the domains you are authorized to view. This does not imply restricted domains have no issues.".format(heading),
                "mode": "database",
                "sources": ["ai_engine.SchoolImprovementPlan", "ai_engine.SchoolImprovementProgress"],
            }

        lines = [heading + ":"]
        for row in selected[:20]:
            plan = row["plan"]
            execution = row["execution"]
            owner = plan.owner.get_full_name() or plan.owner.username if plan.owner else "Unassigned"
            flags = []
            if execution["overdue"]:
                flags.append("overdue")
            if execution["stalled"]:
                flags.append("stalled")
            if execution["at_risk"] and not flags:
                flags.append("at risk")
            impact = execution["impact"]["label"]
            lines.append(
                "- {} [{}] — {}% progress; owner: {}; target date: {}; {}; {}.".format(
                    plan.title, plan.get_domain_display(), plan.progress_percent,
                    owner, plan.target_date or "not set",
                    ", ".join(flags) if flags else "no execution warning",
                    impact,
                )
            )
        return {
            "answer": "\\n".join(lines),
            "mode": "database",
            "sources": ["ai_engine.SchoolImprovementPlan", "ai_engine.SchoolImprovementProgress", "ai_engine.SchoolImprovementMilestone"],
        }
