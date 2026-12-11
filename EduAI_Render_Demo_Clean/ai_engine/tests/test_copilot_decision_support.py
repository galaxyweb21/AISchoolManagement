from unittest.mock import Mock

from django.test import SimpleTestCase

from ai_engine.services.full_school_database_intelligence import FullSchoolDatabaseIntelligence


class CopilotDecisionSupportTests(SimpleTestCase):
    def setUp(self):
        self.engine = FullSchoolDatabaseIntelligence(user=Mock(), school=Mock())

    def test_domain_specific_critical_thresholds_are_applied(self):
        result = self.engine._school_decision_support([
            {"area": "attendance", "change": -9.0, "message": "Attendance declined."},
            {"area": "academics", "change": -4.0, "message": "Academic average declined."},
            {"area": "finance", "change": -28.0, "message": "Collections declined."},
        ])
        by_area = {item["area"]: item for item in result["priority_actions"]}
        self.assertEqual(by_area["attendance"]["priority"], "critical")
        self.assertEqual(by_area["academics"]["priority"], "high")
        self.assertEqual(by_area["finance"]["priority"], "critical")

    def test_critical_actions_are_ranked_before_high_actions(self):
        result = self.engine._school_decision_support([
            {"area": "academics", "change": -3.5, "message": "Academic decline."},
            {"area": "finance", "change": -30.0, "message": "Collection decline."},
        ])
        self.assertEqual(result["priority_actions"][0]["area"], "finance")
        self.assertEqual(result["priority_actions"][0]["review_rank"], 1)
        self.assertEqual(result["priority_actions"][1]["priority"], "high")

    def test_action_contains_owner_review_window_and_success_measure(self):
        result = self.engine._school_decision_support([
            {"area": "attendance", "change": -4.0, "message": "Attendance decline."},
        ])
        action = result["priority_actions"][0]
        self.assertTrue(action["suggested_owner_role"])
        self.assertTrue(action["review_window"])
        self.assertTrue(action["success_measure"])
        self.assertIn("Attendance decline.", action["evidence"])

    def test_finance_action_requires_reconciliation_before_target_changes(self):
        result = self.engine._school_decision_support([
            {"area": "finance", "change": -12.0, "message": "Collections declined."},
        ])
        action = result["priority_actions"][0]
        self.assertIn("Reconcile invoices", action["recommended_action"])
        self.assertIn("verify posting dates", action["recommended_action"])

    def test_actions_are_advisory_and_not_saved_or_assigned(self):
        result = self.engine._school_decision_support([
            {"area": "academics", "change": -5.0, "message": "Results declined."},
        ])
        action = result["priority_actions"][0]
        self.assertFalse(action["persistent_tracking"])
        self.assertIn("not saved as intervention records", result["tracking_note"])

    def test_no_alerts_means_monitor_not_false_assurance(self):
        result = self.engine._school_decision_support([], {
            "attendance": {"status": "available"},
        })
        self.assertEqual(result["status"], "monitor")
        self.assertEqual(result["action_count"], 0)

    def test_data_gaps_are_reported_without_becoming_alerts(self):
        result = self.engine._school_decision_support([], {
            "academics": {"status": "insufficient_data"},
            "finance": {"status": "permission_denied"},
            "staff": {"status": "available"},
        })
        self.assertEqual(result["action_count"], 0)
        self.assertEqual(
            [(item["area"], item["status"]) for item in result["data_gaps"]],
            [("academics", "insufficient_data"), ("finance", "permission_denied")],
        )

    def test_unknown_domain_is_not_assigned_a_guessed_action(self):
        result = self.engine._school_decision_support([
            {"area": "transport", "change": -50, "message": "Vehicle count changed."},
        ])
        self.assertEqual(result["priority_actions"], [])

    def test_missing_change_does_not_fabricate_magnitude_or_criticality(self):
        result = self.engine._school_decision_support([
            {"area": "attendance", "message": "Attendance review alert."},
        ])
        action = result["priority_actions"][0]
        self.assertEqual(action["priority"], "high")
        self.assertIsNone(action["observed_change"])
        self.assertIn("magnitude was unavailable", action["priority_reason"])

    def test_malformed_alerts_are_ignored(self):
        result = self.engine._school_decision_support([None, "attendance", 3, {}])
        self.assertEqual(result["priority_actions"], [])

    def test_management_action_plan_phrase_is_recognized(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.answer("Prepare a management action plan for our school")
        self.assertEqual(result["mode"], "permission_denied")

    def test_decision_brief_phrase_is_recognized(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.answer("Give me a school decision brief")
        self.assertEqual(result["mode"], "permission_denied")

    def test_what_should_we_do_first_phrase_is_recognized(self):
        self.engine.can = Mock(return_value=False)
        result = self.engine.answer("What should we do first?")
        self.assertEqual(result["mode"], "permission_denied")


    def test_staff_and_communication_alerts_have_domain_specific_owners(self):
        result = self.engine._school_decision_support([
            {"area": "staff", "change": -9.0, "message": "Staff attendance declined."},
            {"area": "communications", "change": -22.0, "message": "Delivery rate declined."},
        ])
        by_area = {item["area"]: item for item in result["priority_actions"]}
        self.assertEqual(by_area["staff"]["priority"], "critical")
        self.assertEqual(by_area["communications"]["priority"], "critical")
        self.assertIn("HR", by_area["staff"]["suggested_owner_role"])
        self.assertIn("communications", by_area["communications"]["suggested_owner_role"].lower())

    def test_library_snapshot_is_review_item_not_a_fabricated_trend(self):
        result = self.engine._school_decision_support([
            {
                "area": "library", "change": None,
                "message": "3 of 12 open library loans are overdue.",
                "basis": "current_operational_snapshot",
            },
        ])
        action = result["priority_actions"][0]
        self.assertEqual(action["priority"], "high")
        self.assertIsNone(action["observed_change"])
        self.assertIn("current operational backlog", action["priority_reason"])
        self.assertIn("overdue open-loan count", action["success_measure"])
