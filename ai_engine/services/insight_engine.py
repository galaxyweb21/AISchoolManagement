from ai_engine.models import AIInsight, StudentRiskAssessment
from finance.models import Invoice
from django.utils.timezone import localdate


class InsightEngine:
    @staticmethod
    def generate(school, permissions=None):
        can_view_risk = (
            permissions is None
            or bool(getattr(permissions, "can_view_risk", False))
        )
        can_view_finance = (
            permissions is None
            or bool(getattr(permissions, "can_view_finance", False))
        )

        # Do not erase another domain's insights when the current user cannot
        # view that domain. Finance insight rows remain stored but are filtered
        # from unauthorized dashboard responses.
        visible_sources = []
        if can_view_risk:
            visible_sources.append("Risk Engine")
        if can_view_finance:
            visible_sources.append("Finance Engine")
        if visible_sources:
            AIInsight.objects.filter(
                school=school,
                source__in=visible_sources,
            ).delete()

        if can_view_risk:
            high_risk = StudentRiskAssessment.objects.filter(
                school=school,
                risk_band="HIGH",
            ).count()
            if high_risk:
                AIInsight.objects.create(
                    school=school,
                    title="High Risk Students",
                    message="{} students need intervention.".format(high_risk),
                    level="CRITICAL",
                    source="Risk Engine",
                )

        if can_view_finance:
            overdue = Invoice.objects.filter(
                school=school,
                status__in=("UNPAID", "PARTIAL"),
                due_date__lt=localdate(),
            ).count()
            if overdue:
                AIInsight.objects.create(
                    school=school,
                    title="Outstanding Fees",
                    message="{} invoices are overdue.".format(overdue),
                    level="WARNING",
                    source="Finance Engine",
                )
