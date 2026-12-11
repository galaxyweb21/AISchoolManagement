from datetime import date
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from ai_engine.services.school_improvement_planner import SchoolImprovementPlannerService


class SchoolImprovementPlannerServiceTests(SimpleTestCase):
    def test_can_access_accepts_school_report_permission(self):
        with patch(
            "ai_engine.services.school_improvement_planner.get_ai_permissions",
            return_value=SimpleNamespace(
                can_view_school_reports=True, can_view_school_intelligence=False
            ),
        ):
            self.assertTrue(SchoolImprovementPlannerService.can_access(object()))

    def test_can_access_rejects_user_without_schoolwide_permission(self):
        with patch(
            "ai_engine.services.school_improvement_planner.get_ai_permissions",
            return_value=SimpleNamespace(
                can_view_school_reports=False, can_view_school_intelligence=False
            ),
        ):
            self.assertFalse(SchoolImprovementPlannerService.can_access(object()))

    def test_build_suggestions_requires_school_and_permission(self):
        user = object()
        with patch.object(SchoolImprovementPlannerService, "can_access", return_value=False):
            with self.assertRaises(PermissionError):
                SchoolImprovementPlannerService.build_suggestions(
                    SimpleNamespace(pk=1), user, today=date(2026, 12, 11)
                )

    def test_build_suggestions_only_returns_authorized_declining_domains(self):
        user = object()
        permissions = SimpleNamespace(
            can_view_school_reports=True,
            can_view_school_intelligence=False,
            can_view_attendance=True,
            can_view_student_results=True,
            can_view_class_results=False,
            can_view_finance=False,
            can_view_fees=False,
            can_view_staff=False,
        )
        benchmark = {
            "comparisons": [
                {
                    "key": "attendance", "label": "Student attendance",
                    "status": "available", "direction": "declining",
                    "current_rate": 72.0, "previous_rate": 80.0,
                    "change_percentage_points": -8.0,
                    "current_count": 100, "previous_count": 90,
                    "current_period": "current 30 days", "previous_period": "previous 30 days",
                    "source": "attendance.Attendance",
                },
                {
                    "key": "finance", "label": "Invoice settlement",
                    "status": "available", "direction": "declining",
                    "current_rate": 50.0, "previous_rate": 70.0,
                    "change_percentage_points": -20.0,
                    "current_count": 20, "previous_count": 20,
                    "current_period": "Term 1", "previous_period": "Term 1 last year",
                    "source": "finance.Invoice",
                },
                {
                    "key": "academics", "label": "Academic performance",
                    "status": "available", "direction": "improving",
                    "current_rate": 70.0, "previous_rate": 65.0,
                    "change_percentage_points": 5.0,
                    "current_count": 50, "previous_count": 50,
                    "current_period": "Term 1", "previous_period": "Term 1 last year",
                    "source": "assessments.TerminalResult",
                },
                {
                    "key": "staff", "label": "Staff attendance",
                    "status": "restricted", "direction": "restricted",
                    "current_rate": None, "previous_rate": None,
                    "change_percentage_points": None, "source": "Role permissions",
                },
            ]
        }
        with patch.object(SchoolImprovementPlannerService, "can_access", return_value=True), patch(
            "ai_engine.services.school_improvement_planner.get_ai_permissions",
            return_value=permissions,
        ), patch(
            "ai_engine.services.school_performance_benchmark.SchoolPerformanceBenchmarkService.build",
            return_value=benchmark,
        ):
            result = SchoolImprovementPlannerService.build_suggestions(
                SimpleNamespace(pk=1), user, today=date(2026, 12, 11)
            )
        self.assertEqual(len(result["suggestions"]), 1)
        suggestion = result["suggestions"][0]
        self.assertEqual(suggestion["domain"], "attendance")
        self.assertEqual(suggestion["baseline_value"], Decimal("72.0"))
        self.assertEqual(suggestion["target_value"], Decimal("80.0"))
        self.assertIn("100 records", suggestion["evidence_summary"])
        self.assertEqual(suggestion["priority"], "HIGH")

    def test_declines_smaller_than_two_points_are_not_suggested(self):
        permissions = SimpleNamespace(
            can_view_school_reports=True, can_view_school_intelligence=False,
            can_view_attendance=True,
        )
        benchmark = {"comparisons": [{
            "key": "attendance", "label": "Student attendance",
            "status": "available", "direction": "declining",
            "current_rate": 78.5, "previous_rate": 80.0,
            "change_percentage_points": -1.5,
            "current_count": 10, "previous_count": 10,
            "current_period": "current", "previous_period": "previous",
            "source": "attendance.Attendance",
        }]}
        with patch.object(SchoolImprovementPlannerService, "can_access", return_value=True), patch(
            "ai_engine.services.school_improvement_planner.get_ai_permissions",
            return_value=permissions,
        ), patch(
            "ai_engine.services.school_performance_benchmark.SchoolPerformanceBenchmarkService.build",
            return_value=benchmark,
        ):
            result = SchoolImprovementPlannerService.build_suggestions(
                SimpleNamespace(pk=1), object(), today=date(2026, 12, 11)
            )
        self.assertEqual(result["suggestions"], [])

    def test_target_is_capped_at_one_hundred(self):
        self.assertEqual(SchoolImprovementPlannerService._target(98.0, -8.0), 100.0)

    def test_large_decline_is_critical(self):
        permissions = SimpleNamespace(
            can_view_school_reports=True, can_view_school_intelligence=False,
            can_view_attendance=True,
        )
        benchmark = {"comparisons": [{
            "key": "attendance", "label": "Student attendance",
            "status": "available", "direction": "declining",
            "current_rate": 60.0, "previous_rate": 75.0,
            "change_percentage_points": -15.0,
            "current_count": 10, "previous_count": 10,
            "current_period": "current", "previous_period": "previous",
            "source": "attendance.Attendance",
        }]}
        with patch.object(SchoolImprovementPlannerService, "can_access", return_value=True), patch(
            "ai_engine.services.school_improvement_planner.get_ai_permissions",
            return_value=permissions,
        ), patch(
            "ai_engine.services.school_performance_benchmark.SchoolPerformanceBenchmarkService.build",
            return_value=benchmark,
        ):
            result = SchoolImprovementPlannerService.build_suggestions(
                SimpleNamespace(pk=1), object(), today=date(2026, 12, 11)
            )
        self.assertEqual(result["suggestions"][0]["priority"], "CRITICAL")
        self.assertEqual(result["suggestions"][0]["target_value"], Decimal("75.0"))

    def test_decimal_parser_accepts_valid_values(self):
        value, error = SchoolImprovementPlannerService.parse_optional_decimal("73.25", "Baseline")
        self.assertIsNone(error)
        self.assertEqual(value, Decimal("73.25"))

    def test_decimal_parser_allows_blank_optional_values(self):
        value, error = SchoolImprovementPlannerService.parse_optional_decimal("", "Baseline")
        self.assertIsNone(error)
        self.assertIsNone(value)

    def test_decimal_parser_rejects_invalid_values(self):
        value, error = SchoolImprovementPlannerService.parse_optional_decimal("not-a-number", "Target")
        self.assertIsNone(value)
        self.assertTrue(error)

    def test_decimal_parser_rejects_values_outside_decimal_field_range(self):
        value, error = SchoolImprovementPlannerService.parse_optional_decimal("1000000", "Target")
        self.assertIsNone(value)
        self.assertTrue(error)

    def test_suggestion_methodology_explains_draft_approval_boundary(self):
        permissions = SimpleNamespace(
            can_view_school_reports=True, can_view_school_intelligence=False,
            can_view_attendance=True,
        )
        with patch.object(SchoolImprovementPlannerService, "can_access", return_value=True), patch(
            "ai_engine.services.school_improvement_planner.get_ai_permissions",
            return_value=permissions,
        ), patch(
            "ai_engine.services.school_performance_benchmark.SchoolPerformanceBenchmarkService.build",
            return_value={"comparisons": []},
        ):
            result = SchoolImprovementPlannerService.build_suggestions(
                SimpleNamespace(pk=1), object(), today=date(2026, 12, 11)
            )
        self.assertIn("remain drafts", result["methodology"])
