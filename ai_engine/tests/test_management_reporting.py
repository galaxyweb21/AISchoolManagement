from datetime import date, datetime, timezone as dt_timezone
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase

from ai_engine.services.management_reporting import ManagementReportingService


class ManagementReportingServiceTests(SimpleTestCase):
    def test_can_access_uses_whole_school_report_permission(self):
        with patch(
            "ai_engine.services.management_reporting.get_ai_permissions",
            return_value=SimpleNamespace(
                can_view_school_reports=True, can_view_school_intelligence=False
            ),
        ):
            self.assertTrue(ManagementReportingService.can_access(object()))

    def test_can_access_denies_department_only_permissions(self):
        with patch(
            "ai_engine.services.management_reporting.get_ai_permissions",
            return_value=SimpleNamespace(
                can_view_school_reports=False, can_view_school_intelligence=False
            ),
        ):
            self.assertFalse(ManagementReportingService.can_access(object()))

    def test_snapshot_denies_user_without_school_wide_permission(self):
        with patch(
            "ai_engine.services.management_reporting.get_ai_permissions",
            return_value=SimpleNamespace(
                can_view_school_reports=False, can_view_school_intelligence=False
            ),
        ):
            with self.assertRaises(PermissionError):
                ManagementReportingService.build_snapshot(
                    SimpleNamespace(name="Demo School"), object(), today=date(2026, 12, 10)
                )

    def test_snapshot_keeps_only_action_counts_not_action_records(self):
        permissions = SimpleNamespace(
            can_view_school_reports=True, can_view_school_intelligence=True
        )
        executive = {
            "overall": {"score": 82, "status": "Stable", "available_domains": 2},
            "domains": [{"key": "attendance", "score": 82, "status": "available"}],
            "alerts": [],
            "data_gaps": [],
            "action_summary": {
                "open": 4, "overdue": 1, "blocked": 0, "completed_recently": 2,
                "items": [SimpleNamespace(title="private action title")],
            },
            "benchmarking": {"comparisons": []},
            "methodology": "test method",
        }
        with patch(
            "ai_engine.services.management_reporting.get_ai_permissions",
            return_value=permissions,
        ), patch(
            "ai_engine.services.executive_command_center.ExecutiveCommandCenterService.build",
            return_value=executive,
        ):
            snapshot = ManagementReportingService.build_snapshot(
                SimpleNamespace(name="Demo School"), object(), today=date(2026, 12, 10)
            )
        self.assertEqual(snapshot["action_summary"]["open"], 4)
        self.assertNotIn("items", snapshot["action_summary"])
        self.assertEqual(snapshot["period_start"], "2026-11-11")

    def test_weekly_schedule_selects_next_occurrence(self):
        now = datetime(2026, 12, 9, 10, 0, tzinfo=dt_timezone.utc)  # Wednesday
        result = ManagementReportingService.next_run("WEEKLY", weekday=0, now=now)
        self.assertEqual(result.date(), date(2026, 12, 14))
        self.assertEqual(result.hour, 9)

    def test_weekly_schedule_moves_to_next_week_when_today_time_passed(self):
        now = datetime(2026, 12, 14, 10, 0, tzinfo=dt_timezone.utc)
        result = ManagementReportingService.next_run("WEEKLY", weekday=0, now=now)
        self.assertEqual(result.date(), date(2026, 12, 21))

    def test_monthly_schedule_selects_next_month(self):
        now = datetime(2026, 12, 10, 10, 0, tzinfo=dt_timezone.utc)
        result = ManagementReportingService.next_run("MONTHLY", month_day=5, now=now)
        self.assertEqual(result.date(), date(2027, 1, 5))

    def test_monthly_schedule_keeps_future_day_in_current_month(self):
        now = datetime(2026, 12, 2, 8, 0, tzinfo=dt_timezone.utc)
        result = ManagementReportingService.next_run("MONTHLY", month_day=5, now=now)
        self.assertEqual(result.date(), date(2026, 12, 5))

    def test_monthly_schedule_rejects_day_29(self):
        with self.assertRaises(ValueError):
            ManagementReportingService.next_run(
                "MONTHLY", month_day=29,
                now=datetime(2026, 12, 1, tzinfo=dt_timezone.utc),
            )

    def test_csv_export_contains_benchmark_and_protects_formula_cells(self):
        snapshot = {
            "school_name": "=1+1",
            "as_of": "2026-12-10",
            "period_start": "2026-11-11",
            "period_end": "2026-12-10",
            "overall": {"score": 75, "status": "Stable", "available_domains": 1},
            "domains": [{
                "label": "Attendance", "status": "available", "score": 75,
                "display": "75%", "detail": "Verified", "source": "attendance.Attendance",
            }],
            "action_summary": {"open": 1, "overdue": 0, "blocked": 0, "completed_recently": 0},
            "alerts": [],
            "benchmarking": {"comparisons": [{
                "label": "Attendance", "status": "available", "current_rate": 75,
                "previous_rate": 80, "change_percentage_points": -5,
                "summary": "Declined", "source": "attendance.Attendance",
            }]},
            "methodology": "Method",
        }
        content = ManagementReportingService.render_csv(snapshot)
        self.assertIn("'=1+1", content)
        self.assertIn("Declined", content)
        self.assertIn("School health", content)

    def test_pdf_export_returns_valid_pdf_bytes(self):
        snapshot = {
            "school_name": "Demo School",
            "as_of": "2026-12-10",
            "period_start": "2026-11-11",
            "period_end": "2026-12-10",
            "overall": {"score": 75, "status": "Stable", "available_domains": 1},
            "domains": [{
                "label": "Attendance", "status": "available", "score": 75,
                "display": "75%", "detail": "Attendance evidence", "source": "attendance.Attendance",
            }],
            "alerts": [],
            "data_gaps": [],
            "action_summary": {"open": 1, "overdue": 0, "blocked": 0, "completed_recently": 0},
            "benchmarking": {"comparisons": []},
            "methodology": "Aggregate evidence only.",
        }
        pdf = ManagementReportingService.render_pdf(snapshot)
        self.assertTrue(pdf.startswith(b"%PDF"))
