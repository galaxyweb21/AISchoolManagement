from datetime import date, datetime
from decimal import Decimal
from types import SimpleNamespace

from django.test import SimpleTestCase

from ai_engine.services.school_improvement_execution import SchoolImprovementExecutionService


class _RelatedItems(list):
    def all(self):
        return self

    def order_by(self, *args, **kwargs):
        return self

    def first(self):
        return self[0] if self else None


def _plan(**overrides):
    values = {
        "status": "IN_PROGRESS",
        "target_date": date(2026, 12, 20),
        "progress_percent": 40,
        "updated_at": datetime(2026, 12, 1, 9, 0),
        "baseline_value": Decimal("60.00"),
        "target_value": Decimal("80.00"),
        "current_value": Decimal("70.00"),
        "milestones": _RelatedItems(),
        "progress_entries": _RelatedItems(),
    }
    values.update(overrides)
    return SimpleNamespace(**values)


class SchoolImprovementExecutionServiceTests(SimpleTestCase):
    def test_plan_is_overdue_after_target_date(self):
        result = SchoolImprovementExecutionService.classify_plan(
            _plan(target_date=date(2026, 12, 10)),
            today=date(2026, 12, 17),
        )
        self.assertTrue(result["overdue"])
        self.assertTrue(result["at_risk"])

    def test_stalled_plan_requires_no_recent_evidence(self):
        result = SchoolImprovementExecutionService.classify_plan(
            _plan(updated_at=datetime(2026, 11, 1, 9, 0)),
            today=date(2026, 12, 17),
        )
        self.assertTrue(result["stalled"])

    def test_numeric_impact_does_not_claim_target_attained_early(self):
        result = SchoolImprovementExecutionService.classify_plan(
            _plan(), today=date(2026, 12, 10)
        )
        self.assertTrue(result["impact"]["measurable"])
        self.assertEqual(result["impact"]["change"], Decimal("10.00"))
        self.assertFalse(result["impact"]["target_attained"])
        self.assertEqual(result["impact"]["label"], "Target not yet attained")

    def test_decreasing_target_uses_decreasing_direction(self):
        result = SchoolImprovementExecutionService.classify_plan(
            _plan(
                baseline_value=Decimal("80.00"),
                target_value=Decimal("50.00"),
                current_value=Decimal("45.00"),
            ),
            today=date(2026, 12, 10),
        )
        self.assertEqual(result["impact"]["direction"], "decrease")
        self.assertTrue(result["impact"]["target_attained"])

    def test_missing_numeric_values_are_not_treated_as_success(self):
        result = SchoolImprovementExecutionService.classify_plan(
            _plan(current_value=None), today=date(2026, 12, 10)
        )
        self.assertFalse(result["impact"]["measurable"])
        self.assertIsNone(result["impact"]["target_attained"])

    def test_completed_plan_is_not_flagged_overdue(self):
        result = SchoolImprovementExecutionService.classify_plan(
            _plan(status="COMPLETED", target_date=date(2026, 12, 1)),
            today=date(2026, 12, 17),
        )
        self.assertFalse(result["overdue"])
