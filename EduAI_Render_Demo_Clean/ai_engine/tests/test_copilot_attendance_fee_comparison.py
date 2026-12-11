from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from ai_engine.services.full_school_database_intelligence import FullSchoolDatabaseIntelligence


class CopilotAttendanceFeeComparisonTests(SimpleTestCase):
    def setUp(self):
        self.engine = FullSchoolDatabaseIntelligence(user=Mock(), school=Mock())

    def test_requires_attendance_finance_and_class_comparison_intent(self):
        self.assertIsNone(self.engine.attendance_fee_collection_comparison(
            "show attendance and fee collections by class"
        ))
        self.assertIsNone(self.engine.attendance_fee_collection_comparison(
            "compare attendance by class"
        ))

    def test_finance_permission_is_checked_before_database_access(self):
        with patch.object(self.engine, "can", side_effect=lambda capability: capability == "attendance"):
            result = self.engine.attendance_fee_collection_comparison(
                "compare attendance and fee collections by class this term"
            )
        self.assertEqual(result["mode"], "permission_denied")

    def test_student_scope_failure_stops_comparison(self):
        self.engine.can = Mock(return_value=True)
        with patch("ai_engine.services.role_ai_policy.get_student_scope", return_value="class"):
            result = self.engine.attendance_fee_collection_comparison(
                "compare attendance and fee collections by class this term"
            )
        self.assertEqual(result["mode"], "scope_verification_failed")
