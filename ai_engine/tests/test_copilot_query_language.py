from django.test import SimpleTestCase

from ai_engine.services.copilot_query_language import normalize_school_query


class CopilotQueryLanguageTests(SimpleTestCase):
    def test_pupil_and_learner_terms_normalize_to_student_vocabulary(self):
        self.assertEqual(
            normalize_school_query("How many pupils and learners are enrolled?"),
            "How many students and students are enrolled?",
        )

    def test_british_spelling_variants_normalize(self):
        self.assertEqual(
            normalize_school_query("Analyse student behaviour and enrolment"),
            "Analyze student behavior and enrollment",
        )

    def test_school_fees_phrase_normalizes(self):
        self.assertEqual(normalize_school_query("How much school fees are due?"),
                         "How much fees are due?")

    def test_roll_call_phrase_normalizes(self):
        self.assertEqual(normalize_school_query("Show the roll call for today"),
                         "Show the attendance for today")

    def test_class_register_phrase_normalizes(self):
        self.assertEqual(normalize_school_query("Check the class register"),
                         "Check the attendance")

    def test_case_is_preserved_for_aliases(self):
        self.assertEqual(normalize_school_query("PUPILS"), "STUDENTS")
        self.assertEqual(normalize_school_query("Learner"), "Student")

    def test_ambiguous_terms_are_not_rewritten(self):
        question = "Which class has a free period and who will pay?"
        self.assertEqual(normalize_school_query(question), question)

    def test_empty_and_non_string_values_are_safe(self):
        self.assertEqual(normalize_school_query(""), "")
        self.assertEqual(normalize_school_query(None), "")
