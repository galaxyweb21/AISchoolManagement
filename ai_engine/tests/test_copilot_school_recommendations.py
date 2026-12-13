from unittest.mock import Mock

from django.test import SimpleTestCase

from ai_engine.services.full_school_database_intelligence import FullSchoolDatabaseIntelligence


class CopilotSchoolRecommendationTests(SimpleTestCase):
    def setUp(self):
        self.engine = FullSchoolDatabaseIntelligence(user=Mock(), school=Mock())

    def test_attendance_alert_produces_evidence_linked_action(self):
        alerts = [{
            "area": "attendance",
            "severity": "attention",
            "change": -4.5,
            "message": "Recorded attendance rate declined by at least 3 percentage points.",
        }]
        recommendations = self.engine._school_trend_recommendations(alerts)
        self.assertEqual(len(recommendations), 1)
        self.assertEqual(recommendations[0]["area"], "attendance")
        self.assertIn("4.5 percentage points", recommendations[0]["evidence"])
        self.assertIn("register completion", recommendations[0]["recommended_action"])
        self.assertEqual(recommendations[0]["basis"], "verified historical database comparison")

    def test_academic_alert_recommends_subject_and_class_review(self):
        recommendations = self.engine._school_trend_recommendations([{
            "area": "academics", "severity": "attention", "change": -3.2,
            "message": "Completed results declined.",
        }])
        self.assertEqual(len(recommendations), 1)
        self.assertIn("subject and class", recommendations[0]["recommended_action"])
        self.assertIn("3.2 percentage points", recommendations[0]["evidence"])

    def test_finance_alert_recommends_reconciliation_not_assumption(self):
        recommendations = self.engine._school_trend_recommendations([{
            "area": "finance", "severity": "attention", "change": -12.0,
            "message": "Confirmed collections declined.",
        }])
        self.assertEqual(len(recommendations), 1)
        self.assertIn("reconcile", recommendations[0]["recommended_action"])
        self.assertIn("not", recommendations[0]["recommended_action"])

    def test_unknown_alert_area_is_not_guessed(self):
        recommendations = self.engine._school_trend_recommendations([{
            "area": "transport", "message": "Some indicator changed."
        }])
        self.assertEqual(recommendations, [])

    def test_malformed_alert_is_ignored(self):
        recommendations = self.engine._school_trend_recommendations([None, "attendance", 7])
        self.assertEqual(recommendations, [])

    def test_no_alerts_produce_no_intervention_recommendations(self):
        self.assertEqual(self.engine._school_trend_recommendations([]), [])

    def test_multiple_alert_areas_create_non_causal_observation(self):
        observations = self.engine._school_cross_domain_observations([
            {"area": "attendance"}, {"area": "academics"}, {"area": "attendance"}
        ])
        self.assertEqual(len(observations), 1)
        self.assertEqual(observations[0]["areas"], ["academics", "attendance"])
        self.assertIn("does not establish", observations[0]["observation"])

    def test_single_area_does_not_create_cross_domain_claim(self):
        self.assertEqual(
            self.engine._school_cross_domain_observations([{"area": "attendance"}]),
            [],
        )

    def test_new_management_recommendation_phrase_is_recognized(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.answer("What should management focus on?")
        self.assertEqual(result["mode"], "permission_denied")

    def test_new_cross_module_phrase_is_recognized(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.answer("Run cross-module analytics for our school")
        self.assertEqual(result["mode"], "permission_denied")


    def test_staff_attendance_alert_produces_hr_review_action(self):
        recommendations = self.engine._school_trend_recommendations([{
            "area": "staff", "severity": "attention", "change": -4.0,
            "message": "Recorded staff attendance rate declined.",
        }])
        self.assertEqual(len(recommendations), 1)
        self.assertIn("approved leave", recommendations[0]["recommended_action"])
        self.assertEqual(recommendations[0]["basis"], "verified historical database comparison")

    def test_communication_alert_recommends_delivery_log_review(self):
        recommendations = self.engine._school_trend_recommendations([{
            "area": "communications", "severity": "attention", "change": -12.0,
            "message": "Confirmed notification delivery rate declined.",
        }])
        self.assertEqual(len(recommendations), 1)
        self.assertIn("failed notification logs", recommendations[0]["recommended_action"])
        self.assertIn("approved communication workflow", recommendations[0]["recommended_action"])

    def test_library_backlog_recommends_status_verification(self):
        recommendations = self.engine._school_trend_recommendations([{
            "area": "library", "severity": "attention", "change": None,
            "message": "3 of 12 open library loans are overdue (25.0%).",
            "basis": "current_operational_snapshot",
        }])
        self.assertEqual(len(recommendations), 1)
        self.assertIn("current return status", recommendations[0]["recommended_action"])
        self.assertEqual(recommendations[0]["basis"], "current_operational_snapshot")
