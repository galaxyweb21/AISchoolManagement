from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from ai_engine.services.full_school_database_intelligence import FullSchoolDatabaseIntelligence


class CopilotExecutiveSchoolIntelligenceTests(SimpleTestCase):
    def setUp(self):
        self.engine = FullSchoolDatabaseIntelligence(user=Mock(), school=Mock())

    def test_unrelated_question_does_not_trigger_executive_summary(self):
        self.assertIsNone(self.engine.executive_school_intelligence("show today's attendance"))

    def test_executive_summary_phrase_is_recognized(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.answer("Executive Summary for our school")
        self.assertIsNotNone(result)
        self.assertIn("permission", result["mode"])

    def test_all_domain_permissions_are_checked(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.executive_school_intelligence("school-wide overview")
        self.assertEqual(result["mode"], "permission_denied")
        self.assertEqual(self.engine.can.call_count, 5)

    def test_scoped_user_without_student_queryset_fails_closed(self):
        self.engine.can = Mock(return_value=True)
        with patch(
            "ai_engine.services.role_ai_policy.get_student_scope",
            return_value="class",
        ):
            result = self.engine.executive_school_intelligence("school-wide overview")
        self.assertEqual(result["mode"], "scope_verification_failed")

    def test_scope_lookup_error_fails_closed(self):
        self.engine.can = Mock(return_value=True)
        with patch(
            "ai_engine.services.role_ai_policy.get_student_scope",
            side_effect=RuntimeError("scope unavailable"),
        ):
            result = self.engine.executive_school_intelligence("executive summary")
        self.assertEqual(result["mode"], "scope_verification_failed")
