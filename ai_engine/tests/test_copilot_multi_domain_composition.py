from unittest.mock import Mock

from django.test import SimpleTestCase

from ai_engine.services.full_school_database_intelligence import FullSchoolDatabaseIntelligence


class CopilotMultiDomainCompositionTests(SimpleTestCase):
    def setUp(self):
        self.engine = FullSchoolDatabaseIntelligence(user=Mock(), school=Mock())

    def test_domain_detection_finds_multiple_requested_areas(self):
        domains = self.engine.detect_requested_domains(
            "Compare student attendance, academic results and fee payments this term"
        )
        self.assertEqual(domains, ["attendance", "academics", "finance"])

    def test_staff_attendance_is_not_mistaken_for_staff_directory_request(self):
        self.assertEqual(
            self.engine.detect_requested_domains("Show staff attendance this week"),
            ["attendance"],
        )

    def test_staff_payroll_is_a_distinct_domain_from_attendance(self):
        self.assertEqual(
            self.engine.detect_requested_domains("Compare staff attendance and payroll"),
            ["attendance", "staff"],
        )

    def test_explicit_staff_domain_is_detected_in_three_area_question(self):
        self.assertEqual(
            self.engine.detect_requested_domains(
                "Compare attendance, academic results, fee payments and staff"
            ),
            ["attendance", "academics", "finance", "staff"],
        )

    def test_leave_is_not_counted_as_a_redundant_staff_directory_domain(self):
        self.assertEqual(
            self.engine.detect_requested_domains("Compare staff attendance and current leave"),
            ["attendance", "leave"],
        )

    def test_single_domain_does_not_trigger_composition(self):
        self.assertIsNone(self.engine.multi_domain_answer("show student attendance this week"))

    def test_two_verified_components_are_composed_with_source_attribution(self):
        self.engine.attendance = Mock(return_value={
            "answer": "Attendance: 90%", "data": {"rate": 90}, "mode": "verified_database",
            "sources": ["attendance_records"],
        })
        self.engine.finance_summary = Mock(return_value={
            "answer": "Fees collected: 500", "data": {"collected": 500}, "mode": "verified_database",
            "sources": ["payments"],
        })
        result = self.engine.multi_domain_answer("Compare attendance and fee payments this term")
        self.assertEqual(result["mode"], "verified_multi_domain")
        self.assertIn("Attendance: 90%", result["answer"])
        self.assertIn("Fees collected: 500", result["answer"])
        self.assertEqual(result["data"]["attendance"]["rate"], 90)
        self.assertEqual(result["data"]["finance"]["collected"], 500)
        self.assertEqual(result["source_attribution"]["attendance"], ["attendance_records"])
        self.assertEqual(result["source_attribution"]["finance"], ["payments"])

    def test_scope_failure_aborts_combined_answer(self):
        self.engine.attendance = Mock(return_value={
            "answer": "Attendance unavailable", "mode": "scope_verification_failed",
        })
        self.engine.finance_summary = Mock(return_value={
            "answer": "Fees: 500", "mode": "verified_database",
        })
        result = self.engine.multi_domain_answer("Compare attendance and fee payments")
        self.assertEqual(result["mode"], "scope_verification_failed")
        self.assertNotIn("Fees: 500", result["answer"])

    def test_source_model_is_used_when_specialist_does_not_supply_sources_list(self):
        self.engine.attendance = Mock(return_value={
            "answer": "Attendance verified", "mode": "verified_database",
            "data": {"source_model": "attendance.StudentAttendance"},
        })
        self.engine.finance_summary = Mock(return_value={
            "answer": "Fees verified", "mode": "verified_database",
            "data": {"source_model": "finance.Payment"},
        })
        result = self.engine.multi_domain_answer("Compare attendance and fee payments")
        self.assertEqual(result["source_attribution"]["attendance"], ["attendance.StudentAttendance"])
        self.assertEqual(result["source_attribution"]["finance"], ["finance.Payment"])
        self.assertIn("attendance.StudentAttendance", result["answer"])
        self.assertIn("finance.Payment", result["answer"])

    def test_staff_payroll_uses_payroll_specialist_not_staff_directory(self):
        self.engine.attendance = Mock(return_value={
            "answer": "Attendance: 90%", "mode": "verified_database",
        })
        self.engine.operational_metrics = Mock(return_value={
            "answer": "Approved payroll: GH₵2,000", "mode": "verified_database",
            "data": {"amount": "2000"}, "sources": ["staff.PayrollRun"],
        })
        self.engine.staff_question = Mock(return_value=None)
        result = self.engine.multi_domain_answer("Compare staff attendance and payroll")
        self.assertIn("Approved payroll: GH₵2,000", result["answer"])
        self.engine.operational_metrics.assert_called_once()
        self.engine.staff_question.assert_not_called()

    def test_permission_denied_result_is_never_labelled_verified(self):
        self.engine.attendance = Mock(return_value={
            "answer": "Attendance: 90%", "mode": "verified_database",
            "data": {"rate": 90},
        })
        self.engine.finance_summary = Mock(return_value={
            "answer": "You do not have permission to access financial information.",
            "mode": "permission_denied", "data": {"secret": "must not leak"},
        })
        result = self.engine.multi_domain_answer("Compare attendance and fee payments")
        self.assertEqual(result["mode"], "verified_multi_domain_partial")
        self.assertIn("Attendance: 90%", result["answer"])
        self.assertIn("access was denied", result["answer"])
        self.assertNotIn("secret", str(result["data"]))
        self.assertEqual(result["intent"]["unresolved_domains"], ["finance"])

    def test_database_unavailable_is_not_included_as_a_verified_section(self):
        self.engine.attendance = Mock(return_value={
            "answer": "Attendance cannot be calculated", "mode": "database_unavailable",
            "data": {"unverified": True},
        })
        self.engine.finance_summary = Mock(return_value={
            "answer": "Fees cannot be calculated", "mode": "database_error",
        })
        result = self.engine.multi_domain_answer("Compare attendance and fee payments")
        self.assertEqual(result["mode"], "multi_domain_unavailable")
        self.assertEqual(result["data"], {})
        self.assertNotIn("unverified", str(result["data"]))

    def test_unresolved_requested_domain_is_disclosed(self):
        self.engine.attendance = Mock(return_value={
            "answer": "Attendance: 90%", "mode": "verified_database",
        })
        self.engine.finance_summary = Mock(return_value=None)
        result = self.engine.multi_domain_answer("Compare attendance and fee payments")
        self.assertEqual(result["mode"], "verified_multi_domain_partial")
        self.assertIn("Not included", result["answer"])
        self.assertIn("Finance", result["answer"])
