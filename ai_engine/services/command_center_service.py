from ai_engine.models import (
    GeneratedExam,
    StudentRiskAssessment,
    ReportCard,
    ParentChatMessage,
    AIActivity,
    AIInsight,
)

from finance.models import Invoice

from ai_engine.services.health_score import SchoolHealthService
from ai_engine.services.executive_command_center import ExecutiveCommandCenterService
from ai_engine.services.insight_engine import InsightEngine
from ai_engine.services.recommendation_engine import RecommendationEngine
from ai_engine.models import AIAutomationTask


class CommandCenterService:
    """
    Builds the complete context for the AI Command Center.
    """

    @staticmethod
    def build_dashboard(school, permissions=None):
        # -----------------------------------
        # School Health
        # -----------------------------------

        health = SchoolHealthService.calculate(school, permissions=permissions)

        # Executive scorecard is read-only and applies each domain permission
        # before querying its source records.
        executive_command_center = ExecutiveCommandCenterService.build(
            school, permissions
        ) if permissions is not None else None

        # -----------------------------------
        # AI Insights
        # -----------------------------------


        try:
            InsightEngine.generate(school, permissions=permissions)
        except Exception:
            pass

        insights = (
            AIInsight.objects
            .filter(school=school)
            .order_by("-created_at")
        )
        if permissions is not None:
            if not getattr(permissions, "can_view_finance", False):
                insights = insights.exclude(source="Finance Engine")
            if not getattr(permissions, "can_view_risk", False):
                insights = insights.exclude(source="Risk Engine")
        insights = insights[:20]

        # -----------------------------------
        # Dashboard Statistics
        # -----------------------------------

        generated_exams = (
            GeneratedExam.objects.filter(school=school).count()
            if permissions is None or getattr(permissions, "can_view_exams", False)
            else None
        )

        high_risk_students = (
            StudentRiskAssessment.objects.filter(
                school=school,
                risk_band="HIGH"
            ).count()
            if permissions is None or getattr(permissions, "can_view_risk", False)
            else None
        )

        report_cards = (
            ReportCard.objects.filter(school=school).count()
            if permissions is None or getattr(permissions, "can_view_school_reports", False)
            else None
        )

        parent_chats = ParentChatMessage.objects.filter(
            school=school
        ).count()

        outstanding_invoices = (
            Invoice.objects.filter(
                school=school,
                status__in=["UNPAID", "PARTIAL"]
            ).count()
            if permissions is None or getattr(permissions, "can_view_finance", False)
            else None
        )

        # -----------------------------------
        # AI Recommendations
        # -----------------------------------

        recommendations = RecommendationEngine.get_recommendations(
            school, permissions=permissions
        )

        # -----------------------------------
        # Timeline
        # -----------------------------------

        recent_activity = (
            AIActivity.objects
            .filter(school=school)
            .select_related("created_by")
            .order_by("-created_at")[:10]
        )


        automation_tasks = (
            AIAutomationTask.objects
                .filter(
                school=school,
                status="PENDING"
            )
                .order_by("-created_at")[:10]
        )

        return {
            "health": health,
            "executive_command_center": executive_command_center,
            "insights": insights,
            "generated_exams": generated_exams,
            "high_risk_students": high_risk_students,
            "report_cards": report_cards,
            "parent_chats": parent_chats,
            "outstanding_invoices": outstanding_invoices,
            "recommendations": recommendations,
            "recent_activity": recent_activity,
            "automation_tasks": automation_tasks,
        }