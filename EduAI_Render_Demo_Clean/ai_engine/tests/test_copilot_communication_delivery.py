from django.test import SimpleTestCase
from unittest.mock import patch

from ai_engine.services.full_school_database_intelligence import FullSchoolDatabaseIntelligence


class CopilotCommunicationDeliveryTests(SimpleTestCase):
    def test_notification_questions_route_to_communications(self):
        questions = (
            "Give me the notification delivery summary",
            "How many failed notifications were recorded this month?",
            "Show SMS delivery status by channel",
            "How many unread notifications do we have?",
            "Show communication logs by category",
        )
        for question in questions:
            with self.subTest(question=question):
                self.assertEqual(
                    FullSchoolDatabaseIntelligence.plan_question(question)["domain"],
                    "communications",
                )

    def test_communication_permission_is_required(self):
        engine = FullSchoolDatabaseIntelligence(user=object(), school=object())
        with patch.object(engine, "can", return_value=False):
            result = engine.communication_delivery_intelligence("show failed notifications")
        self.assertEqual(result["mode"], "permission_denied")

    def test_unrelated_question_is_not_claimed(self):
        engine = FullSchoolDatabaseIntelligence(user=object(), school=object())
        self.assertIsNone(engine.communication_delivery_intelligence("how many students are enrolled"))

    def test_online_exam_intent_keeps_its_specific_route(self):
        self.assertEqual(
            FullSchoolDatabaseIntelligence.plan_question("Show online exam attempts" )["domain"],
            "online_exams",
        )
