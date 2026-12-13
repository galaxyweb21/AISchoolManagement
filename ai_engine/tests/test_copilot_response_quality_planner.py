from django.test import SimpleTestCase

from ai_engine.services.full_school_database_intelligence import FullSchoolDatabaseIntelligence


class CopilotResponseQualityPlannerTests(SimpleTestCase):
    def plan(self, question):
        return FullSchoolDatabaseIntelligence.plan_question(question)

    def test_compare_action_precedes_generic_show_and_count_words(self):
        plan = self.plan("Show and compare attendance totals against last term")
        self.assertEqual(plan["action"], "compare")

    def test_trend_action_is_recognized(self):
        plan = self.plan("Show the attendance trend over time")
        self.assertEqual(plan["action"], "trend")

    def test_breakdown_action_is_recognized(self):
        plan = self.plan("Give me a breakdown of notification delivery by channel")
        self.assertEqual(plan["action"], "breakdown")

    def test_previous_term_takes_priority_over_current_term_substring(self):
        plan = self.plan("Compare results with the previous term")
        self.assertEqual(plan["period"], "previous_term")

    def test_natural_finance_and_academic_synonyms_are_classified(self):
        finance = self.plan("How much money was received from fees this term?")
        academics = self.plan("Summarize student achievement and learning outcomes")
        self.assertEqual(finance["domain"], "finance")
        self.assertEqual(academics["domain"], "academics")
