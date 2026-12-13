"""Evidence-backed school improvement planning.

Suggestions are deterministic summaries of authorized benchmark declines. They
are drafts only: no plan or management action is approved automatically.
"""
from datetime import timedelta
from decimal import Decimal, InvalidOperation

from django.utils.timezone import localdate

from ai_engine.services.permissions import get_ai_permissions


class SchoolImprovementPlannerService:
    """Build improvement suggestions and safe school-scoped plan summaries."""

    DOMAIN_PERMISSION_FIELDS = {
        "attendance": ("can_view_attendance",),
        "academics": ("can_view_student_results", "can_view_class_results", "can_view_classes"),
        "finance": ("can_view_finance", "can_view_fees"),
        "staff": ("can_view_staff",),
        "operations": ("can_view_school_intelligence",),
        "general": ("can_view_school_intelligence",),
    }

    @classmethod
    def can_access(cls, user):
        permissions = get_ai_permissions(user)
        return bool(
            getattr(permissions, "can_view_school_reports", False)
            or getattr(permissions, "can_view_school_intelligence", False)
        )

    @classmethod
    def allowed_domains(cls, user):
        permissions = get_ai_permissions(user)
        return [
            domain for domain, fields in cls.DOMAIN_PERMISSION_FIELDS.items()
            if any(bool(getattr(permissions, field, False)) for field in fields)
        ]

    @staticmethod
    def _target(current, change):
        # Improvement targets are deliberately modest and capped at 100%.
        increment = max(5.0, abs(float(change or 0)))
        return round(min(100.0, float(current) + increment), 1)

    @classmethod
    def build_suggestions(cls, school, user, today=None):
        """Return draft recommendations only for authorized declining domains."""
        if not school or not cls.can_access(user):
            raise PermissionError("Your role cannot access school improvement planning.")

        from ai_engine.services.school_performance_benchmark import (
            SchoolPerformanceBenchmarkService,
        )

        today = today or localdate()
        permissions = get_ai_permissions(user)
        benchmark = SchoolPerformanceBenchmarkService.build(
            school, permissions, today=today
        )
        suggestions = []
        for comparison in benchmark.get("comparisons", []):
            if comparison.get("status") != "available":
                continue
            if comparison.get("direction") != "declining":
                continue
            current = comparison.get("current_rate")
            change = comparison.get("change_percentage_points")
            if current is None or change is None or float(change) > -2.0:
                continue

            domain = comparison.get("key")
            if domain not in cls.DOMAIN_PERMISSION_FIELDS:
                continue
            if not any(
                bool(getattr(permissions, field, False))
                for field in cls.DOMAIN_PERMISSION_FIELDS[domain]
            ):
                continue
            target = cls._target(current, change)
            label = comparison.get("label", domain.title())
            severity = abs(float(change))
            priority = "CRITICAL" if severity >= 10 else "HIGH" if severity >= 5 else "MEDIUM"
            suggestions.append({
                "domain": domain,
                "title": "Improve {}".format(label.lower()),
                "problem_statement": (
                    "{} declined by {} percentage points compared with the previous "
                    "comparable period.".format(label, severity)
                ),
                "objective": (
                    "Improve {} from {}% to at least {}% by the target review date."
                    .format(label.lower(), current, target)
                ),
                "evidence_summary": (
                    "Current: {}% ({} records; {}). Previous: {}% ({} records; {}). "
                    "This recommendation is based on the comparable-period benchmark."
                ).format(
                    current, comparison.get("current_count", 0),
                    comparison.get("current_period", ""),
                    comparison.get("previous_rate"),
                    comparison.get("previous_count", 0),
                    comparison.get("previous_period", ""),
                ),
                "source_reference": str(comparison.get("source", ""))[:255],
                "baseline_value": Decimal(str(current)),
                "target_value": Decimal(str(target)),
                "measurement_unit": "%",
                "success_measure": (
                    "Reach at least {}% on the next comparable measurement, "
                    "using the same source definition.".format(target)
                ),
                "priority": priority,
                "review_date": today + timedelta(days=30),
                "target_date": today + timedelta(days=90),
                "current_period": comparison.get("current_period", ""),
                "previous_period": comparison.get("previous_period", ""),
                "change_percentage_points": change,
            })
        return {
            "suggestions": suggestions,
            "methodology": (
                "Only authorized benchmark domains with a measured decline of at least "
                "2 percentage points are suggested. Restricted and insufficient data "
                "are excluded. Suggestions remain drafts until an authorized manager "
                "approves them."
            ),
            "as_of": today,
        }

    @staticmethod
    def parse_optional_decimal(value, label):
        raw = (value or "").strip()
        if not raw:
            return None, None
        try:
            number = Decimal(raw)
        except (InvalidOperation, TypeError, ValueError):
            return None, "{} must be a valid number.".format(label)
        if not number.is_finite() or number < 0 or number > Decimal('999999.99'):
            return None, "{} must be between 0 and 1,000,000.".format(label)
        return number.quantize(Decimal("0.01")), None
