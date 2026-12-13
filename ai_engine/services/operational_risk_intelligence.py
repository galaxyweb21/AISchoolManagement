"""Permission-gated, school-scoped operational risk indicators.

This service only aggregates existing records. It does not send notifications,
change loan statuses, or update staff attendance records.
"""
import logging

from django.db.models import Q

logger = logging.getLogger(__name__)


class SchoolOperationalRiskIntelligence:
    """Collect cautious operational signals from supported school modules."""

    @staticmethod
    def _attendance_window(queryset):
        total = queryset.exclude(status="EXCUSED").count()
        attended = queryset.filter(status__in=("PRESENT", "LATE")).count()
        rate = round(attended * 100.0 / total, 2) if total else None
        return {
            "recorded_non_excused": total,
            "present_or_late": attended,
            "rate": rate,
        }

    @classmethod
    def collect(
        cls, school, prior_start, prior_end, recent_start, today,
        include_staff=False, include_operations=False,
    ):
        """Return section data and alerts using explicit school filters."""
        sections = {}
        alerts = []

        if include_staff:
            try:
                from attendance.models import StaffAttendance

                base = StaffAttendance.objects.filter(
                    school=school,
                    staff__school=school,
                )

                previous = cls._attendance_window(
                    base.filter(date__gte=prior_start, date__lte=prior_end)
                )
                recent = cls._attendance_window(
                    base.filter(date__gte=recent_start, date__lte=today)
                )
                change = (
                    round(recent["rate"] - previous["rate"], 2)
                    if recent["rate"] is not None and previous["rate"] is not None
                    else None
                )
                status = "available" if change is not None else "insufficient_data"
                sections["staff_attendance"] = {
                    "status": status,
                    "previous_30_days": previous,
                    "recent_30_days": recent,
                    "change_percentage_points": change,
                }
                if change is not None and change <= -3:
                    alerts.append({
                        "area": "staff",
                        "severity": "attention",
                        "change": change,
                        "message": (
                            "Recorded staff attendance rate declined by at least "
                            "3 percentage points between the two 30-day windows."
                        ),
                        "basis": "verified_historical_comparison",
                    })
            except Exception:
                logger.exception("Operational staff attendance intelligence unavailable")
                sections["staff_attendance"] = {"status": "unavailable"}

        if include_operations:
            try:
                from communication.models import NotificationLog

                notifications = NotificationLog.objects.filter(school=school)

                def delivery_window(start, end):
                    window = notifications.filter(
                        created_at__date__gte=start,
                        created_at__date__lte=end,
                    )
                    terminal = window.filter(status__in=("DELIVERED", "READ", "FAILED"))
                    delivered = terminal.filter(status__in=("DELIVERED", "READ")).count()
                    failed = terminal.filter(status="FAILED").count()
                    attempted = delivered + failed
                    rate = round(delivered * 100.0 / attempted, 2) if attempted else None
                    return {
                        "terminal_attempts": attempted,
                        "delivered_or_read": delivered,
                        "failed": failed,
                        "delivery_rate": rate,
                    }

                previous = delivery_window(prior_start, prior_end)
                recent = delivery_window(recent_start, today)
                change = (
                    round(recent["delivery_rate"] - previous["delivery_rate"], 2)
                    if recent["delivery_rate"] is not None
                    and previous["delivery_rate"] is not None
                    else None
                )
                sections["communications"] = {
                    "status": "available" if change is not None else "insufficient_data",
                    "previous_30_days": previous,
                    "recent_30_days": recent,
                    "change_percentage_points": change,
                    "measurement_note": (
                        "Delivery rate uses terminal DELIVERED/READ/FAILED records. "
                        "Pending, queued and sent-but-not-confirmed records are excluded."
                    ),
                }
                if change is not None and change <= -10:
                    alerts.append({
                        "area": "communications",
                        "severity": "attention",
                        "change": change,
                        "message": (
                            "Confirmed notification delivery rate declined by at least "
                            "10 percentage points between the two 30-day windows."
                        ),
                        "basis": "verified_historical_comparison",
                    })
            except Exception:
                logger.exception("Operational communication intelligence unavailable")
                sections["communications"] = {"status": "unavailable"}

            try:
                from library.models import BookBorrowing

                open_loans = BookBorrowing.objects.filter(
                    school=school,
                    book__school=school,
                    status__in=("ACTIVE", "OVERDUE"),
                )
                overdue_loans = open_loans.filter(
                    Q(status="OVERDUE")
                    | Q(status="ACTIVE", due_date__lt=today)
                )
                open_count = open_loans.count()
                overdue_count = overdue_loans.count()
                overdue_rate = (
                    round(overdue_count * 100.0 / open_count, 2)
                    if open_count else None
                )
                sections["library"] = {
                    "status": "available",
                    "open_loans": open_count,
                    "overdue_loans": overdue_count,
                    "overdue_rate_percent": overdue_rate,
                    "measurement_note": (
                        "This is a current overdue-loan snapshot, not a historical trend."
                    ),
                }
                if overdue_count:
                    alerts.append({
                        "area": "library",
                        "severity": "attention",
                        "change": None,
                        "message": (
                            "{} of {} open library loan(s) are overdue{}.".format(
                                overdue_count,
                                open_count,
                                " ({:.1f}%)".format(overdue_rate)
                                if overdue_rate is not None else "",
                            )
                        ),
                        "basis": "current_operational_snapshot",
                    })
            except Exception:
                logger.exception("Operational library intelligence unavailable")
                sections["library"] = {"status": "unavailable"}

        return {"sections": sections, "alerts": alerts}
