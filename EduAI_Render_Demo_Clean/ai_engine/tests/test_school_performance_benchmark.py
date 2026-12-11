from datetime import date
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from django.test import SimpleTestCase

from ai_engine.services.school_performance_benchmark import (
    SchoolPerformanceBenchmarkService as Benchmarks,
)


class SchoolPerformanceBenchmarkTests(SimpleTestCase):
    def test_rate_returns_none_for_empty_period(self):
        self.assertIsNone(Benchmarks._rate(0, 0))

    def test_rate_rounds_to_one_decimal_place(self):
        self.assertEqual(Benchmarks._rate(2, 3), 66.7)

    def test_comparison_marks_improvement(self):
        result = Benchmarks._comparison(
            "attendance", "Attendance",
            {"rate": 90.0, "count": 90, "period": "Current"},
            {"rate": 82.0, "count": 82, "period": "Previous"},
            "attendance.Attendance",
        )
        self.assertEqual(result["direction"], "improving")
        self.assertEqual(result["change_percentage_points"], 8.0)

    def test_comparison_marks_decline(self):
        result = Benchmarks._comparison(
            "attendance", "Attendance",
            {"rate": 70.0}, {"rate": 80.0}, "attendance.Attendance",
        )
        self.assertEqual(result["direction"], "declining")
        self.assertEqual(result["change_percentage_points"], -10.0)

    def test_comparison_marks_unchanged(self):
        result = Benchmarks._comparison(
            "finance", "Settlement",
            {"rate": 75.0}, {"rate": 75.0}, "finance.Invoice",
        )
        self.assertEqual(result["direction"], "unchanged")
        self.assertEqual(result["change_percentage_points"], 0.0)

    def test_missing_period_is_not_treated_as_zero(self):
        result = Benchmarks._comparison(
            "academics", "Academics",
            {"rate": 80.0}, {"rate": None}, "assessments.TerminalResult",
        )
        self.assertEqual(result["status"], "insufficient_data")
        self.assertIsNone(result["change_percentage_points"])

    def test_restricted_domains_are_not_queried(self):
        permissions = SimpleNamespace(
            can_view_attendance=False,
            can_view_student_results=False,
            can_view_finance=False,
            can_view_staff=False,
        )
        with patch.object(Benchmarks, "_attendance") as attendance, \
             patch.object(Benchmarks, "_academics") as academics, \
             patch.object(Benchmarks, "_finance") as finance, \
             patch.object(Benchmarks, "_staff") as staff:
            result = Benchmarks.build(
                school=SimpleNamespace(pk=7),
                permissions=permissions,
                today=date(2026, 12, 10),
            )
        self.assertTrue(all(item["status"] == "restricted"
                            for item in result["comparisons"]))
        attendance.assert_not_called()
        academics.assert_not_called()
        finance.assert_not_called()
        staff.assert_not_called()

    def test_authorized_domains_are_built(self):
        permissions = SimpleNamespace(
            can_view_attendance=True,
            can_view_student_results=True,
            can_view_finance=True,
            can_view_staff=True,
        )
        available = {
            "status": "available", "direction": "unchanged",
            "current_rate": 80.0, "previous_rate": 80.0,
            "change_percentage_points": 0.0,
        }
        with patch.object(Benchmarks, "_attendance", return_value=dict(available)) as attendance, \
             patch.object(Benchmarks, "_academics", return_value=dict(available)) as academics, \
             patch.object(Benchmarks, "_finance", return_value=dict(available)) as finance, \
             patch.object(Benchmarks, "_staff", return_value=dict(available)) as staff:
            result = Benchmarks.build(
                school=SimpleNamespace(pk=7),
                permissions=permissions,
                today=date(2026, 12, 10),
            )
        self.assertEqual(len(result["comparisons"]), 4)
        attendance.assert_called_once()
        academics.assert_called_once()
        finance.assert_called_once()
        staff.assert_called_once()

    def test_academic_comparison_uses_only_matched_student_subject_pairs(self):
        latest = SimpleNamespace(
            name="First Term", start_date=date(2026, 9, 1),
            end_date=date(2026, 12, 10), pk=2,
        )
        previous = SimpleNamespace(
            name="First Term", start_date=date(2025, 9, 1),
            end_date=date(2025, 12, 10), pk=1,
        )
        current_rows = [
            (1, "Maths", 80), (1, "English", 90), (2, "Maths", 70),
        ]
        previous_rows = [
            (1, "Maths", 70), (1, "English", 80), (3, "Maths", 99),
        ]
        current_qs, previous_qs = MagicMock(), MagicMock()
        current_qs.values_list.return_value = current_rows
        previous_qs.values_list.return_value = previous_rows
        base = MagicMock()
        base.filter.side_effect = lambda **kwargs: (
            current_qs if kwargs.get("academic_term") == latest else previous_qs
        )
        school = SimpleNamespace(pk=7)
        with patch.object(Benchmarks, "_comparable_terms", return_value=(latest, previous)), \
             patch("assessments.models.TerminalResult.objects.filter", return_value=base) as query:
            result = Benchmarks._academics(school)
        query.assert_called_once_with(
            school=school, student__school=school,
            status="COMPLETE", final_score__isnull=False,
        )
        self.assertEqual(result["current_count"], 2)
        self.assertEqual(result["current_rate"], 85.0)
        self.assertEqual(result["previous_rate"], 75.0)
        self.assertEqual(result["change_percentage_points"], 10.0)

    def test_academic_comparison_requires_two_same_named_terms(self):
        with patch.object(Benchmarks, "_comparable_terms", return_value=(None, None)), \
             patch("assessments.models.TerminalResult.objects.filter") as query:
            result = Benchmarks._academics(SimpleNamespace(pk=7))
        self.assertEqual(result["status"], "insufficient_data")
        query.assert_not_called()

    def test_term_selection_is_school_scoped_and_matches_term_name(self):
        latest = SimpleNamespace(name="First Term", end_date=date(2026, 12, 10))
        previous = object()
        terms = MagicMock()
        terms.order_by.return_value.first.return_value = latest
        previous_qs = MagicMock()
        previous_qs.order_by.return_value.first.return_value = previous
        manager = MagicMock()
        manager.filter.side_effect = [terms, previous_qs]
        with patch("school.models.AcademicTerm.objects", manager):
            selected = Benchmarks._comparable_terms(SimpleNamespace(pk=12))
        self.assertEqual(selected, (latest, previous))
        manager.filter.assert_any_call(academic_year__school=SimpleNamespace(pk=12))
        manager.filter.assert_called_with(
            academic_year__school=SimpleNamespace(pk=12),
            name="First Term", end_date__lt=date(2026, 12, 10),
        )
