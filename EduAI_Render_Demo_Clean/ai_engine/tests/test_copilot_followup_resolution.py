from django.test import SimpleTestCase

from ai_engine.services.copilot_followup import resolve_follow_up_question


class CopilotFollowUpResolutionTests(SimpleTestCase):
    def test_compare_that_inherits_previous_user_topic(self):
        history = [{"role": "user", "content": "How many students were absent this term?"}]
        self.assertEqual(
            resolve_follow_up_question("Compare that with last term", history),
            "Compare How many students were absent with last term",
        )

    def test_breakdown_follow_up_inherits_reporting_period(self):
        history = [{"role": "user", "content": "Give me attendance totals this term"}]
        self.assertEqual(
            resolve_follow_up_question("Which classes had the highest absences?", history),
            "Which classes had the highest absences this term",
        )

    def test_new_topic_is_not_rewritten(self):
        history = [{"role": "user", "content": "How many students were absent this term?"}]
        question = "How much fees were collected this month?"
        self.assertEqual(resolve_follow_up_question(question, history), question)

    def test_assistant_answer_is_never_used_as_topic(self):
        history = [
            {"role": "user", "content": "How many students were absent this term?"},
            {"role": "assistant", "content": "24 students were absent."},
        ]
        self.assertEqual(
            resolve_follow_up_question("Compare that with last term", history),
            "Compare How many students were absent with last term",
        )


    def test_follow_up_chain_keeps_original_topic_for_comparison(self):
        history = [
            {"role": "user", "content": "Give me attendance totals this term"},
            {"role": "assistant", "content": "Attendance summary..."},
            {"role": "user", "content": "Which classes had the highest absences?"},
            {"role": "assistant", "content": "Class summaries..."},
        ]
        self.assertEqual(
            resolve_follow_up_question("Compare that with last term", history),
            "Compare attendance totals with last term",
        )

    def test_follow_up_chain_retains_most_recent_reporting_period(self):
        history = [
            {"role": "user", "content": "Give me attendance totals this term"},
            {"role": "user", "content": "Which classes had the highest absences? last week"},
        ]
        self.assertEqual(
            resolve_follow_up_question("Break that down by students", history),
            "Break that down by students last week",
        )

    def test_without_prior_user_question_returns_original(self):
        question = "Compare that with last term"
        self.assertEqual(
            resolve_follow_up_question(question, [{"role": "assistant", "content": "Done"}]),
            question,
        )
