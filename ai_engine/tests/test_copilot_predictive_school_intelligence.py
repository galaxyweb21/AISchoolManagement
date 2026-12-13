from unittest.mock import Mock, patch

from django.test import SimpleTestCase

from ai_engine.services.full_school_database_intelligence import FullSchoolDatabaseIntelligence


class PredictiveSchoolIntelligenceTests(SimpleTestCase):
    def setUp(self):
        self.engine = FullSchoolDatabaseIntelligence(user=Mock(), school=Mock())

    def test_unrelated_question_does_not_trigger_predictive_analysis(self):
        self.assertIsNone(self.engine.predictive_school_intelligence("show today's attendance"))

    def test_predictive_school_question_is_routed(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.answer("Give me predictive school intelligence")
        self.assertIsNotNone(result)
        self.assertIn("permission", result["mode"])

    def test_each_domain_permission_is_checked(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.predictive_school_intelligence("school trends")
        self.assertEqual(result["mode"], "permission_denied")
        self.assertEqual(self.engine.can.call_count, 6)

    def test_scoped_user_without_student_queryset_fails_closed(self):
        self.engine.can = Mock(return_value=True)
        with patch("ai_engine.services.role_ai_policy.get_student_scope", return_value="class"):
            result = self.engine.predictive_school_intelligence("school trends")
        self.assertEqual(result["mode"], "scope_verification_failed")

    def test_scope_lookup_error_fails_closed(self):
        self.engine.can = Mock(return_value=True)
        with patch("ai_engine.services.role_ai_policy.get_student_scope", side_effect=RuntimeError("scope unavailable")):
            result = self.engine.predictive_school_intelligence("school trends")
        self.assertEqual(result["mode"], "scope_verification_failed")


    def test_school_operational_risk_query_is_routed(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.answer("Give me school operational risk intelligence")
        self.assertEqual(result["mode"], "permission_denied")
