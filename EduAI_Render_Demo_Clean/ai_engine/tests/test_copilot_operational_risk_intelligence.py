from datetime import date
from types import SimpleNamespace
from unittest.mock import Mock, call, patch

from django.test import SimpleTestCase

from ai_engine.services.operational_risk_intelligence import (
    SchoolOperationalRiskIntelligence,
)


class SchoolOperationalRiskIntelligenceTests(SimpleTestCase):
    def setUp(self):
        self.school = SimpleNamespace(pk=42)

    def test_staff_attendance_is_school_scoped_and_decline_is_flagged(self):
        queryset = Mock()
        queryset.filter.side_effect = [Mock(), Mock()]
        previous = {
            "recorded_non_excused": 100,
            "present_or_late": 96,
            "rate": 96.0,
        }
        recent = {
            "recorded_non_excused": 100,
            "present_or_late": 91,
            "rate": 91.0,
        }
        with patch(
            "attendance.models.StaffAttendance.objects.filter",
            return_value=queryset,
        ) as manager_filter, patch.object(
            SchoolOperationalRiskIntelligence,
            "_attendance_window",
            side_effect=[previous, recent],
        ):
            result = SchoolOperationalRiskIntelligence.collect(
                school=self.school,
                prior_start=date(2026, 10, 1),
                prior_end=date(2026, 10, 30),
                recent_start=date(2026, 10, 31),
                today=date(2026, 11, 29),
                include_staff=True,
            )

        manager_filter.assert_called_once_with(
            school=self.school,
            staff__school=self.school,
        )
        self.assertEqual(result["sections"]["staff_attendance"]["change_percentage_points"], -5.0)
        self.assertEqual(result["alerts"][0]["area"], "staff")

    def test_communications_and_library_are_school_scoped_and_reported_separately(self):
        previous_window, recent_window = Mock(), Mock()
        notifications = Mock()
        notifications.filter.side_effect = [previous_window, recent_window]

        previous_terminal, recent_terminal = Mock(), Mock()
        previous_window.filter.return_value = previous_terminal
        recent_window.filter.return_value = recent_terminal

        previous_delivered, previous_failed = Mock(), Mock()
        recent_delivered, recent_failed = Mock(), Mock()
        previous_delivered.count.return_value = 95
        previous_failed.count.return_value = 5
        recent_delivered.count.return_value = 80
        recent_failed.count.return_value = 20
        previous_terminal.filter.side_effect = [previous_delivered, previous_failed]
        recent_terminal.filter.side_effect = [recent_delivered, recent_failed]

        open_loans, overdue_loans = Mock(), Mock()
        open_loans.count.return_value = 12
        overdue_loans.count.return_value = 3
        open_loans.filter.return_value = overdue_loans

        with patch(
            "communication.models.NotificationLog.objects.filter",
            return_value=notifications,
        ) as notification_filter, patch(
            "library.models.BookBorrowing.objects.filter",
            return_value=open_loans,
        ) as borrowing_filter:
            result = SchoolOperationalRiskIntelligence.collect(
                school=self.school,
                prior_start=date(2026, 10, 1),
                prior_end=date(2026, 10, 30),
                recent_start=date(2026, 10, 31),
                today=date(2026, 11, 29),
                include_operations=True,
            )

        notification_filter.assert_called_once_with(school=self.school)
        borrowing_filter.assert_called_once_with(
            school=self.school,
            book__school=self.school,
            status__in=("ACTIVE", "OVERDUE"),
        )
        self.assertEqual(
            result["sections"]["communications"]["change_percentage_points"],
            -15.0,
        )
        self.assertEqual(result["sections"]["library"]["overdue_loans"], 3)
        self.assertEqual(
            {alert["area"] for alert in result["alerts"]},
            {"communications", "library"},
        )

    def test_library_snapshot_does_not_fabricate_a_historical_change(self):
        open_loans, overdue_loans = Mock(), Mock()
        open_loans.count.return_value = 4
        overdue_loans.count.return_value = 1
        open_loans.filter.return_value = overdue_loans

        notifications = Mock()
        previous_window, recent_window = Mock(), Mock()
        notifications.filter.side_effect = [previous_window, recent_window]
        for window in (previous_window, recent_window):
            terminal = Mock()
            window.filter.return_value = terminal
            delivered, failed = Mock(), Mock()
            delivered.count.return_value = 0
            failed.count.return_value = 0
            terminal.filter.side_effect = [delivered, failed]

        with patch(
            "communication.models.NotificationLog.objects.filter",
            return_value=notifications,
        ), patch(
            "library.models.BookBorrowing.objects.filter",
            return_value=open_loans,
        ):
            result = SchoolOperationalRiskIntelligence.collect(
                school=self.school,
                prior_start=date(2026, 10, 1),
                prior_end=date(2026, 10, 30),
                recent_start=date(2026, 10, 31),
                today=date(2026, 11, 29),
                include_operations=True,
            )

        library_alert = next(item for item in result["alerts"] if item["area"] == "library")
        self.assertIsNone(library_alert["change"])
        self.assertEqual(library_alert["basis"], "current_operational_snapshot")


    def test_department_scope_does_not_receive_whole_school_staff_aggregates(self):
        from ai_engine.services.full_school_database_intelligence import (
            FullSchoolDatabaseIntelligence,
        )

        engine = FullSchoolDatabaseIntelligence(
            user=SimpleNamespace(role="HOD"),
            school=self.school,
            allowed_students=Mock(),
        )
        engine.can = Mock(side_effect=lambda capability: capability == "staff")
        with patch(
            "ai_engine.services.role_ai_policy.get_student_scope",
            return_value="department",
        ):
            result = engine.predictive_school_intelligence("school trends")

        self.assertEqual(result["data"]["sections"]["staff"]["status"], "scope_restricted")
        self.assertEqual(
            result["data"]["sections"]["staff_attendance"]["status"],
            "scope_restricted",
        )
        engine.can.assert_any_call("school_intelligence")
