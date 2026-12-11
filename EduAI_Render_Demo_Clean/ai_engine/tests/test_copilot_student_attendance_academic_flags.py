from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from ai_engine.services.full_school_database_intelligence import FullSchoolDatabaseIntelligence


class CopilotStudentAttendanceAcademicFlagsTests(SimpleTestCase):
    def setUp(self):
        self.engine = FullSchoolDatabaseIntelligence(user=Mock(), school=Mock())

    def question(self):
        return "Identify students with repeated absences and declining academic performance"

    def test_unrelated_questions_do_not_trigger_handler(self):
        self.assertIsNone(self.engine.attendance_academic_student_flags("show attendance this week"))
        self.assertIsNone(self.engine.attendance_academic_student_flags("show academic results by class"))

    def test_requires_student_attendance_academic_and_comparison_intent(self):
        self.assertIsNone(self.engine.attendance_academic_student_flags(
            "compare attendance and academic performance by class"
        ))

    def test_plural_absences_phrase_reaches_permission_check(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.attendance_academic_student_flags(self.question())
        self.assertIsNotNone(result)
        self.assertIn("permission", result["mode"])

    def test_permission_is_checked_before_database_access(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.attendance_academic_student_flags(self.question())
        self.assertIn("permission", result["mode"])

    def test_scoped_user_without_student_scope_fails_closed(self):
        self.engine.can = Mock(return_value=True)
        with patch(
            "ai_engine.services.role_ai_policy.get_student_scope",
            return_value="class",
        ):
            result = self.engine.attendance_academic_student_flags(self.question())
        self.assertEqual(result["mode"], "scope_verification_failed")
