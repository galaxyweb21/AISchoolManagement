from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, patch

from django.test import SimpleTestCase

from ai_engine.services.executive_command_center import ExecutiveCommandCenterService


class ExecutiveCommandCenterTests(SimpleTestCase):
    def test_overall_indicator_averages_only_available_domains(self):
        result = ExecutiveCommandCenterService._overall([
            {"status": "available", "score": 80},
            {"status": "available", "score": 60},
            {"status": "restricted", "score": None},
            {"status": "insufficient_data", "score": None},
        ])
        self.assertEqual(result["score"], 70)
        self.assertEqual(result["status"], "Needs attention")
        self.assertEqual(result["available_domains"], 2)

    def test_no_available_domains_does_not_create_zero_score(self):
        result = ExecutiveCommandCenterService._overall([
            {"status": "restricted", "score": None},
            {"status": "insufficient_data", "score": None},
        ])
        self.assertIsNone(result["score"])
        self.assertEqual(result["status"], "Insufficient data")
        self.assertEqual(result["available_domains"], 0)

    def test_finance_domain_is_not_queried_without_finance_permission(self):
        permissions = SimpleNamespace(
            can_view_attendance=False,
            can_view_student_results=True,
            can_view_finance=False,
            can_view_staff=False,
            can_view_school_intelligence=False,
        )
        academic = {
            "key": "academics", "label": "Academic performance",
            "status": "available", "score": 82, "display": "82%",
            "detail": "Test evidence", "source": "test",
        }
        with patch.object(
            ExecutiveCommandCenterService, "_academic_domain", return_value=academic
        ), patch.object(
            ExecutiveCommandCenterService, "_finance_domain"
        ) as finance_domain:
            result = ExecutiveCommandCenterService.build(
                school=SimpleNamespace(pk=1), permissions=permissions
            )
        finance_domain.assert_not_called()
        finance = next(item for item in result["domains"] if item["key"] == "finance")
        self.assertEqual(finance["status"], "restricted")
        self.assertEqual(result["overall"]["score"], 82)

    def test_finance_indicator_is_included_when_authorized(self):
        permissions = SimpleNamespace(
            can_view_attendance=False,
            can_view_student_results=False,
            can_view_finance=True,
            can_view_staff=False,
            can_view_school_intelligence=False,
        )
        finance = {
            "key": "finance", "label": "Invoice settlement",
            "status": "available", "score": 75, "display": "75%",
            "detail": "3 paid, 1 outstanding", "source": "finance.Invoice",
        }
        with patch.object(
            ExecutiveCommandCenterService, "_finance_domain", return_value=finance
        ) as finance_domain:
            result = ExecutiveCommandCenterService.build(
                school=SimpleNamespace(pk=1), permissions=permissions
            )
        finance_domain.assert_called_once()
        self.assertEqual(result["overall"]["score"], 75)
        self.assertEqual(
            next(item for item in result["domains"] if item["key"] == "finance")["status"],
            "available",
        )

    def test_school_intelligence_without_finance_does_not_leak_finance_data(self):
        permissions = SimpleNamespace(
            can_view_attendance=False,
            can_view_student_results=False,
            can_view_finance=False,
            can_view_staff=False,
            can_view_school_intelligence=True,
        )
        operational = {
            "sections": {
                "communications": {
                    "recent_30_days": {"delivery_rate": 96.0},
                },
                "library": {
                    "open_loans": 10, "overdue_loans": 2,
                    "overdue_rate_percent": 20.0,
                },
            },
            "alerts": [],
        }
        action_queryset = MagicMock()
        action_queryset.exclude.return_value = action_queryset
        action_queryset.count.return_value = 0
        action_queryset.filter.return_value.count.return_value = 0
        action_queryset.select_related.return_value.order_by.return_value.__getitem__.return_value = []
        with patch(
            "ai_engine.services.operational_risk_intelligence."
            "SchoolOperationalRiskIntelligence.collect",
            return_value=operational,
        ), patch(
            "ai_engine.models.SchoolManagementAction.objects.filter",
            return_value=action_queryset,
        ), patch.object(
            ExecutiveCommandCenterService, "_finance_domain"
        ) as finance_domain:
            result = ExecutiveCommandCenterService.build(
                school=SimpleNamespace(pk=1), permissions=permissions
            )
        finance_domain.assert_not_called()
        finance = next(item for item in result["domains"] if item["key"] == "finance")
        self.assertEqual(finance["status"], "restricted")
        self.assertEqual(result["overall"]["score"], 88)

    def test_percentage_handles_empty_denominator(self):
        self.assertIsNone(ExecutiveCommandCenterService._percentage(0, 0))
        self.assertEqual(ExecutiveCommandCenterService._percentage(3, 4), 75.0)


    def test_recommendations_skip_finance_and_other_unauthorized_domains(self):
        from ai_engine.services.recommendation_engine import RecommendationEngine

        permissions = SimpleNamespace(
            can_view_finance=False,
            can_view_risk=False,
            can_view_school_reports=False,
        )
        with patch("ai_engine.services.recommendation_engine.Invoice.objects.filter") as invoices, \
             patch("ai_engine.services.recommendation_engine.StudentRiskAssessment.objects.filter") as risk, \
             patch("ai_engine.services.recommendation_engine.ReportCard.objects.filter") as reports:
            result = RecommendationEngine.get_recommendations(
                school=SimpleNamespace(pk=1), permissions=permissions
            )
        self.assertEqual(result, [])
        invoices.assert_not_called()
        risk.assert_not_called()
        reports.assert_not_called()

    def test_insight_generation_does_not_query_finance_when_forbidden(self):
        from ai_engine.services.insight_engine import InsightEngine

        permissions = SimpleNamespace(
            can_view_finance=False,
            can_view_risk=False,
        )
        with patch("ai_engine.services.insight_engine.Invoice.objects.filter") as invoices, \
             patch("ai_engine.services.insight_engine.StudentRiskAssessment.objects.filter") as risk, \
             patch("ai_engine.services.insight_engine.AIInsight.objects.filter") as insights:
            InsightEngine.generate(
                school=SimpleNamespace(pk=1), permissions=permissions
            )
        invoices.assert_not_called()
        risk.assert_not_called()
        insights.assert_not_called()

    def test_health_score_skips_restricted_risk_finance_and_reports(self):
        from ai_engine.services.health_score import SchoolHealthService

        permissions = SimpleNamespace(
            can_view_risk=False,
            can_view_finance=False,
            can_view_school_reports=False,
        )
        student_qs = Mock()
        student_qs.count.return_value = 12
        with patch("ai_engine.services.health_score.Student.objects.filter", return_value=student_qs), \
             patch("ai_engine.services.health_score.StudentRiskAssessment.objects.filter") as risk, \
             patch("ai_engine.services.health_score.Invoice.objects.filter") as invoices, \
             patch("ai_engine.services.health_score.ReportCard.objects.filter") as reports:
            result = SchoolHealthService.calculate(
                school=SimpleNamespace(pk=1), permissions=permissions
            )
        risk.assert_not_called()
        invoices.assert_not_called()
        reports.assert_not_called()
        self.assertIsNone(result["breakdown"]["risk"])
        self.assertIsNone(result["breakdown"]["finance"])
        self.assertIsNone(result["breakdown"]["report_cards"])
        self.assertEqual(result["score"], 100)


    def test_legacy_health_risk_count_is_filtered_to_current_school(self):
        from ai_engine.services.health_score import SchoolHealthService

        school = SimpleNamespace(pk=42)
        permissions = SimpleNamespace(
            can_view_risk=True,
            can_view_finance=False,
            can_view_school_reports=False,
        )
        student_qs = Mock()
        student_qs.count.return_value = 10
        risk_qs = Mock()
        risk_qs.count.return_value = 2
        with patch(
            "ai_engine.services.health_score.Student.objects.filter",
            return_value=student_qs,
        ), patch(
            "ai_engine.services.health_score.StudentRiskAssessment.objects.filter",
            return_value=risk_qs,
        ) as risk_filter:
            result = SchoolHealthService.calculate(school, permissions=permissions)
        risk_filter.assert_called_once_with(school=school, risk_band="HIGH")
        self.assertEqual(result["breakdown"]["risk"], 94)
