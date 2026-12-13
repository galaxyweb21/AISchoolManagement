from django.test import SimpleTestCase

from ai_engine.services.copilot_followup import resolve_follow_up_question


class CopilotAdvancedFollowUpTests(SimpleTestCase):
    def test_what_about_last_term_reuses_topic_and_changes_period(self):
        history = [
            {"role": "user", "content": "How many students were absent this term?"}
        ]
        self.assertEqual(
            resolve_follow_up_question("What about last term?", history),
            "How many students were absent last term",
        )

    def test_and_last_term_reuses_topic(self):
        history = [
            {"role": "user", "content": "Give me attendance totals this term"}
        ]
        self.assertEqual(
            resolve_follow_up_question("And last term?", history),
            "attendance totals last term",
        )

    def test_explicit_period_overrides_inherited_period(self):
        history = [
            {"role": "user", "content": "How much fees were collected last month?"}
        ]
        self.assertEqual(
            resolve_follow_up_question("What about this month?", history),
            "How much fees were collected this month",
        )

    def test_same_for_named_group_reuses_topic_and_period(self):
        history = [
            {"role": "user", "content": "Give me attendance totals this term"}
        ]
        self.assertEqual(
            resolve_follow_up_question("Same for teachers?", history),
            "attendance totals for teachers this term",
        )

    def test_show_same_for_named_class_reuses_topic(self):
        history = [
            {"role": "user", "content": "Give me attendance totals this term"}
        ]
        self.assertEqual(
            resolve_follow_up_question("Show the same for Class 5", history),
            "attendance totals for Class 5 this term",
        )

    def test_academic_year_period_is_supported(self):
        history = [
            {"role": "user", "content": "Summarize attendance this academic year"}
        ]
        self.assertEqual(
            resolve_follow_up_question("What about last academic year?", history),
            "Summarize attendance last academic year",
        )

    def test_term_number_is_supported(self):
        history = [
            {"role": "user", "content": "Summarize attendance this term"}
        ]
        self.assertEqual(
            resolve_follow_up_question("What about second term?", history),
            "Summarize attendance second term",
        )

    def test_assistant_content_is_not_used_as_topic(self):
        history = [
            {"role": "user", "content": "Give me attendance totals this term"},
            {"role": "assistant", "content": "The answer is 999 absent students."},
        ]
        self.assertEqual(
            resolve_follow_up_question("What about last term?", history),
            "attendance totals last term",
        )

    def test_new_topic_is_not_rewritten(self):
        question = "How much fees were collected this month?"
        history = [
            {"role": "user", "content": "How many students were absent this term"}
        ]
        self.assertEqual(resolve_follow_up_question(question, history), question)

    def test_without_user_history_returns_original(self):
        question = "What about last term?"
        history = [
            {"role": "assistant", "content": "Attendance was 42%."}
        ]
        self.assertEqual(resolve_follow_up_question(question, history), question)

    def test_unsupported_or_ambiguous_same_target_is_not_expanded(self):
        question = "Same for last week?"
        history = [
            {"role": "user", "content": "Give me attendance totals this term"}
        ]
        self.assertEqual(
            resolve_follow_up_question(question, history),
            "attendance totals last week",
        )
