from finance.models import Invoice
from ai_engine.models import StudentRiskAssessment, ReportCard
from students.models import Student


class SchoolHealthService:
    """Calculates the legacy 0-100 school health score from authorized domains."""

    @staticmethod
    def calculate(school, permissions=None):
        can_view_risk = (
            permissions is None
            or bool(getattr(permissions, "can_view_risk", False))
        )
        can_view_finance = (
            permissions is None
            or bool(getattr(permissions, "can_view_finance", False))
        )
        can_view_reports = (
            permissions is None
            or bool(getattr(permissions, "can_view_school_reports", False))
        )

        score = 100
        breakdown = {}
        total_students = Student.objects.filter(
            school=school,
            is_active=True,
        ).count()

        if can_view_risk:
            high_risk = StudentRiskAssessment.objects.filter(
                school=school,
                risk_band="HIGH",
            ).count()
            if total_students:
                risk_percent = (high_risk / total_students) * 100
                penalty = min(risk_percent * 0.30, 20)
                score -= penalty
                breakdown["risk"] = round(100 - penalty)
            else:
                breakdown["risk"] = 100
        else:
            breakdown["risk"] = None

        if can_view_finance:
            unpaid = Invoice.objects.filter(
                school=school,
                status__in=["UNPAID", "PARTIAL"],
            ).count()
            if total_students:
                unpaid_percent = (unpaid / total_students) * 100
                penalty = min(unpaid_percent * 0.20, 15)
                score -= penalty
                breakdown["finance"] = round(100 - penalty)
            else:
                breakdown["finance"] = 100
        else:
            breakdown["finance"] = None

        if can_view_reports:
            draft_cards = ReportCard.objects.filter(
                school=school,
                is_finalized=False,
            ).count()
            if total_students:
                draft_percent = (draft_cards / total_students) * 100
                penalty = min(draft_percent * 0.10, 10)
                score -= penalty
                breakdown["report_cards"] = round(100 - penalty)
            else:
                breakdown["report_cards"] = 100
        else:
            breakdown["report_cards"] = None

        score = max(round(score), 0)
        if score >= 95:
            status = "Excellent"
        elif score >= 85:
            status = "Very Good"
        elif score >= 75:
            status = "Good"
        elif score >= 60:
            status = "Needs Attention"
        else:
            status = "Critical"

        return {"score": score, "status": status, "breakdown": breakdown}
