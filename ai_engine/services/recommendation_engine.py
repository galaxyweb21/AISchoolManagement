from finance.models import Invoice
from students.models import Student
from ai_engine.models import StudentRiskAssessment, ReportCard


class RecommendationEngine:
    @staticmethod
    def get_recommendations(school, permissions=None):
        recommendations = []
        can_view_finance = (
            permissions is None
            or bool(getattr(permissions, "can_view_finance", False))
        )
        can_view_risk = (
            permissions is None
            or bool(getattr(permissions, "can_view_risk", False))
        )
        can_view_reports = (
            permissions is None
            or bool(getattr(permissions, "can_view_school_reports", False))
        )

        if can_view_finance:
            overdue = Invoice.objects.filter(
                school=school,
                status__in=["UNPAID", "PARTIAL"],
            ).count()
            if overdue:
                recommendations.append({
                    "icon": "bi-cash-stack",
                    "color": "warning",
                    "title": "Outstanding School Fees",
                    "message": "{} invoices require follow-up.".format(overdue),
                    "url": "finance_insights_dashboard",
                    "domain": "finance",
                })

        if can_view_risk:
            risk = StudentRiskAssessment.objects.filter(
                school=school,
                risk_band="HIGH",
            ).count()
            if risk:
                recommendations.append({
                    "icon": "bi-exclamation-triangle",
                    "color": "danger",
                    "title": "Students At Risk",
                    "message": "{} students need intervention.".format(risk),
                    "url": "risk_dashboard",
                    "domain": "risk",
                })

        if can_view_reports:
            drafts = ReportCard.objects.filter(
                school=school,
                is_finalized=False,
            ).count()
            if drafts:
                recommendations.append({
                    "icon": "bi-file-earmark-text",
                    "color": "primary",
                    "title": "Pending Report Cards",
                    "message": "{} report cards need approval.".format(drafts),
                    "url": "report_card_dashboard",
                    "domain": "reports",
                })

        return recommendations
