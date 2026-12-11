"""Evidence-based executive command-centre scorecard.

All figures are read-only aggregates scoped to the supplied school. A domain
is included in the overall indicator only when the current user's role permits
access and enough source data exists. The result is an operational monitoring
indicator, not an official regulatory rating or a prediction.
"""
import logging

from django.db.models import Avg
from django.utils.timezone import localdate, timedelta

logger = logging.getLogger(__name__)


class ExecutiveCommandCenterService:
    """Build a permission-aware executive overview from verified records."""

    @staticmethod
    def _percentage(numerator, denominator):
        return round((numerator * 100.0 / denominator), 1) if denominator else None

    @staticmethod
    def _overall(domains):
        scores = [
            item["score"] for item in domains
            if item.get("status") == "available"
            and isinstance(item.get("score"), (int, float))
        ]
        if not scores:
            return {
                "score": None,
                "status": "Insufficient data",
                "available_domains": 0,
            }
        score = round(sum(scores) / float(len(scores)))
        if score >= 90:
            status = "Strong"
        elif score >= 75:
            status = "Stable"
        elif score >= 60:
            status = "Needs attention"
        else:
            status = "Critical"
        return {
            "score": score,
            "status": status,
            "available_domains": len(scores),
        }

    @classmethod
    def _attendance_domain(cls, school, recent_start, today):
        from attendance.models import Attendance

        records = Attendance.objects.filter(
            school=school,
            date__gte=recent_start,
            date__lte=today,
        ).exclude(status="EXCUSED")
        total = records.count()
        attended = records.filter(status__in=("PRESENT", "LATE")).count()
        score = cls._percentage(attended, total)
        return {
            "key": "attendance",
            "label": "Student attendance",
            "status": "available" if score is not None else "insufficient_data",
            "score": score,
            "display": "{}%".format(score) if score is not None else "No records",
            "detail": "{} of {} non-excused attendance records were present or late in the last 30 days.".format(
                attended, total
            ),
            "source": "attendance.Attendance",
        }

    @staticmethod
    def _academic_domain(school):
        from assessments.models import TerminalResult

        results = TerminalResult.objects.filter(
            school=school,
            student__school=school,
            status="COMPLETE",
            final_score__isnull=False,
        )
        latest_term_id = (
            results.order_by("-academic_term__start_date", "-updated_at")
            .values_list("academic_term_id", flat=True)
            .first()
        )
        if not latest_term_id:
            return {
                "key": "academics",
                "label": "Academic performance",
                "status": "insufficient_data",
                "score": None,
                "display": "No completed results",
                "detail": "No completed terminal results with a recorded final score were found.",
                "source": "assessments.TerminalResult",
            }
        latest = results.filter(academic_term_id=latest_term_id)
        aggregate = latest.aggregate(average=Avg("final_score"))
        average = aggregate.get("average")
        score = round(float(average), 1) if average is not None else None
        count = latest.count()
        return {
            "key": "academics",
            "label": "Academic performance",
            "status": "available" if score is not None else "insufficient_data",
            "score": score,
            "display": "{}% average".format(score) if score is not None else "No scores",
            "detail": "{} completed student-subject result(s) in the latest recorded term.".format(count),
            "source": "assessments.TerminalResult (COMPLETE only)",
        }

    @classmethod
    def _finance_domain(cls, school):
        from finance.models import Invoice

        invoices = Invoice.objects.filter(school=school).exclude(status="VOID")
        total = invoices.count()
        paid = invoices.filter(status="PAID").count()
        outstanding = invoices.filter(status__in=("UNPAID", "PARTIAL")).count()
        score = cls._percentage(paid, total)
        return {
            "key": "finance",
            "label": "Invoice settlement",
            "status": "available" if score is not None else "insufficient_data",
            "score": score,
            "display": "{}% paid".format(score) if score is not None else "No invoices",
            "detail": "{} paid and {} outstanding invoice(s), excluding void invoices.".format(
                paid, outstanding
            ),
            "source": "finance.Invoice (invoice counts, not cash value)",
        }

    @staticmethod
    def _metric(key, label, score, detail, source, status_override=None):
        status = status_override or (
            "available" if score is not None else "insufficient_data"
        )
        return {
            "key": key,
            "label": label,
            "status": status,
            "score": score,
            "display": "{}%".format(round(score, 1)) if score is not None else "Insufficient data",
            "detail": detail,
            "source": source,
        }

    @classmethod
    def build(cls, school, permissions, today=None):
        today = today or localdate()
        recent_start = today - timedelta(days=29)
        prior_start = recent_start - timedelta(days=30)
        prior_end = recent_start - timedelta(days=1)

        can_attendance = bool(getattr(permissions, "can_view_attendance", False))
        can_academics = bool(getattr(permissions, "can_view_student_results", False))
        can_finance = bool(getattr(permissions, "can_view_finance", False))
        can_staff = bool(getattr(permissions, "can_view_staff", False))
        can_school_intelligence = bool(
            getattr(permissions, "can_view_school_intelligence", False)
        )

        domains = []
        alerts = []
        data_gaps = []

        def add_domain(item):
            domains.append(item)
            if item.get("status") != "available":
                data_gaps.append({
                    "area": item.get("label", item.get("key", "Unknown")),
                    "status": item.get("status", "unavailable"),
                })

        if can_attendance:
            try:
                item = cls._attendance_domain(school, recent_start, today)
                add_domain(item)
                if item.get("status") == "available":
                    from attendance.models import Attendance
                    previous = Attendance.objects.filter(
                        school=school,
                        date__gte=prior_start,
                        date__lte=prior_end,
                    ).exclude(status="EXCUSED")
                    previous_total = previous.count()
                    previous_attended = previous.filter(
                        status__in=("PRESENT", "LATE")
                    ).count()
                    previous_rate = cls._percentage(previous_attended, previous_total)
                    if previous_rate is not None and item["score"] - previous_rate <= -5:
                        alerts.append({
                            "area": "attendance",
                            "severity": "attention",
                            "message": "Student attendance declined by at least 5 percentage points compared with the preceding 30-day period.",
                            "basis": "school_scoped_30_day_comparison",
                        })
            except Exception:
                logger.exception("Executive attendance indicator unavailable")
                add_domain({
                    "key": "attendance", "label": "Student attendance",
                    "status": "unavailable", "score": None,
                    "display": "Unavailable", "detail": "The attendance indicator could not be calculated.",
                    "source": "attendance.Attendance",
                })
        else:
            add_domain({
                "key": "attendance", "label": "Student attendance",
                "status": "restricted", "score": None, "display": "Restricted",
                "detail": "Your role does not include school-wide attendance reporting.",
                "source": "Role permissions",
            })

        if can_academics:
            try:
                add_domain(cls._academic_domain(school))
            except Exception:
                logger.exception("Executive academic indicator unavailable")
                add_domain({
                    "key": "academics", "label": "Academic performance",
                    "status": "unavailable", "score": None,
                    "display": "Unavailable", "detail": "The academic indicator could not be calculated.",
                    "source": "assessments.TerminalResult",
                })
        else:
            add_domain({
                "key": "academics", "label": "Academic performance",
                "status": "restricted", "score": None, "display": "Restricted",
                "detail": "Your role does not include school-wide result reporting.",
                "source": "Role permissions",
            })

        if can_finance:
            try:
                add_domain(cls._finance_domain(school))
            except Exception:
                logger.exception("Executive finance indicator unavailable")
                add_domain({
                    "key": "finance", "label": "Invoice settlement",
                    "status": "unavailable", "score": None,
                    "display": "Unavailable", "detail": "The finance indicator could not be calculated.",
                    "source": "finance.Invoice",
                })
        else:
            add_domain({
                "key": "finance", "label": "Invoice settlement",
                "status": "restricted", "score": None, "display": "Restricted",
                "detail": "Finance figures are excluded because this role is not authorized to view them.",
                "source": "Role permissions",
            })

        operational = {"sections": {}, "alerts": [], "status": "unavailable"}
        if can_staff or can_school_intelligence:
            try:
                from ai_engine.services.operational_risk_intelligence import (
                    SchoolOperationalRiskIntelligence,
                )
                operational = SchoolOperationalRiskIntelligence.collect(
                    school=school,
                    prior_start=prior_start,
                    prior_end=prior_end,
                    recent_start=recent_start,
                    today=today,
                    include_staff=can_staff,
                    include_operations=can_school_intelligence,
                )
            except Exception:
                logger.exception("Executive operational indicators unavailable")

        if can_staff:
            staff = operational.get("sections", {}).get("staff_attendance", {})
            recent = staff.get("recent_30_days", {})
            score = recent.get("rate")
            add_domain(cls._metric(
                "staff", "Staff attendance", score,
                "{} of {} non-excused staff attendance records were present or late in the last 30 days.".format(
                    recent.get("present_or_late", 0), recent.get("recorded_non_excused", 0)
                ) if score is not None else "Insufficient recent staff attendance data.",
                "attendance.StaffAttendance",
                status_override=(
                    "unavailable" if (
                        staff.get("status") == "unavailable"
                        or operational.get("status") == "unavailable"
                    ) else None
                ),
            ))
        else:
            add_domain({
                "key": "staff", "label": "Staff attendance",
                "status": "restricted", "score": None, "display": "Restricted",
                "detail": "Your role does not include staff attendance reporting.",
                "source": "Role permissions",
            })

        if can_school_intelligence:
            sections = operational.get("sections", {})
            communications = sections.get("communications", {})
            communication_rate = communications.get("recent_30_days", {}).get("delivery_rate")
            add_domain(cls._metric(
                "communications", "Communication delivery", communication_rate,
                "Confirmed delivery/read rate in the last 30 days. Pending, queued and unconfirmed sent records are excluded.",
                "communication.NotificationLog",
                status_override=(
                    "unavailable" if (
                        communications.get("status") == "unavailable"
                        or operational.get("status") == "unavailable"
                    ) else None
                ),
            ))

            library = sections.get("library", {})
            overdue_rate = library.get("overdue_rate_percent")
            library_score = round(100.0 - overdue_rate, 1) if overdue_rate is not None else None
            add_domain(cls._metric(
                "library", "Library loan health", library_score,
                "{} overdue loan(s) among {} open loan(s); this is a current snapshot, not a trend.".format(
                    library.get("overdue_loans", 0), library.get("open_loans", 0)
                ),
                "library.BookBorrowing",
                status_override=(
                    "unavailable" if (
                        library.get("status") == "unavailable"
                        or operational.get("status") == "unavailable"
                    ) else None
                ),
            ))
            alerts.extend(operational.get("alerts", []))
        else:
            for key, label in (
                ("communications", "Communication delivery"),
                ("library", "Library loan health"),
            ):
                add_domain({
                    "key": key, "label": label, "status": "restricted",
                    "score": None, "display": "Restricted",
                    "detail": "School-wide operational reporting is not available for this role.",
                    "source": "Role permissions",
                })

        action_summary = {
            "open": 0, "overdue": 0, "blocked": 0, "completed_recently": 0,
            "items": [],
        }
        if can_school_intelligence:
            try:
                from ai_engine.models import SchoolManagementAction
                open_actions = SchoolManagementAction.objects.filter(
                    school=school
                ).exclude(status__in=("COMPLETED", "CANCELLED"))
                action_summary["open"] = open_actions.count()
                action_summary["overdue"] = open_actions.filter(
                    due_date__lt=today
                ).count()
                action_summary["blocked"] = open_actions.filter(status="BLOCKED").count()
                action_summary["completed_recently"] = SchoolManagementAction.objects.filter(
                    school=school,
                    status="COMPLETED",
                    completed_at__date__gte=recent_start,
                    completed_at__date__lte=today,
                ).count()
                action_summary["items"] = list(
                    open_actions.select_related("assigned_to").order_by(
                        "due_date", "-priority", "-created_at"
                    )[:5]
                )
                if action_summary["overdue"]:
                    alerts.append({
                        "area": "management",
                        "severity": "attention",
                        "message": "{} open management action(s) are past their due date.".format(
                            action_summary["overdue"]
                        ),
                        "basis": "school_management_action_register",
                    })
            except Exception:
                logger.exception("Executive management action summary unavailable")
                data_gaps.append({"area": "Management action register", "status": "unavailable"})

        overall = cls._overall(domains)
        try:
            from ai_engine.services.school_performance_benchmark import (
                SchoolPerformanceBenchmarkService,
            )
            benchmarking = SchoolPerformanceBenchmarkService.build(
                school=school, permissions=permissions, today=today
            )
        except Exception:
            logger.exception("Executive performance benchmarking unavailable")
            benchmarking = {"comparisons": [], "methodology": (
                "Performance comparisons are temporarily unavailable."
            )}
        return {
            "as_of": today,
            "overall": overall,
            "benchmarking": benchmarking,
            "domains": domains,
            "alerts": alerts[:8],
            "data_gaps": data_gaps,
            "action_summary": action_summary,
            "methodology": (
                "The executive indicator is the simple average of available, role-authorized domain percentages. "
                "Restricted domains and domains without sufficient source records are excluded, not treated as zero. "
                "Academic performance uses completed terminal results from the latest recorded term; finance uses "
                "invoice counts rather than monetary value; library health is a current overdue-loan snapshot."
            ),
        }
