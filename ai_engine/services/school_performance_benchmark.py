"""School performance benchmarking from comparable, school-scoped records.

Comparisons are read-only. Short-window operational indicators compare two
adjacent 30-day windows; academic and finance indicators compare the latest
recorded term with the most recent earlier term having the same name.
"""
from django.utils.timezone import localdate, timedelta


class SchoolPerformanceBenchmarkService:
    """Build role-aware, evidence-backed performance comparisons."""

    @staticmethod
    def _rate(numerator, denominator):
        return round(numerator * 100.0 / denominator, 1) if denominator else None

    @classmethod
    def _comparison(cls, key, label, current, previous, source, note=""):
        current_rate = current.get("rate")
        previous_rate = previous.get("rate")
        enough = current_rate is not None and previous_rate is not None
        change = round(current_rate - previous_rate, 1) if enough else None
        if not enough:
            status, direction = "insufficient_data", "unavailable"
            summary = "Not enough comparable records in both reporting periods."
        elif change > 0:
            status, direction = "available", "improving"
            summary = "Improved by {} percentage points.".format(change)
        elif change < 0:
            status, direction = "available", "declining"
            summary = "Declined by {} percentage points.".format(abs(change))
        else:
            status, direction = "available", "unchanged"
            summary = "No change between the two reporting periods."
        return {
            "key": key,
            "label": label,
            "status": status,
            "direction": direction,
            "current_rate": current_rate,
            "previous_rate": previous_rate,
            "change_percentage_points": change,
            "current_count": current.get("count", 0),
            "previous_count": previous.get("count", 0),
            "current_period": current.get("period", ""),
            "previous_period": previous.get("period", ""),
            "summary": summary,
            "source": source,
            "note": note,
        }

    @staticmethod
    def _window_rate(queryset):
        total = queryset.exclude(status="EXCUSED").count()
        attended = queryset.filter(status__in=("PRESENT", "LATE")).count()
        rate = SchoolPerformanceBenchmarkService._rate(attended, total)
        return {"rate": rate, "count": total}

    @classmethod
    def _attendance(cls, school, today):
        from attendance.models import Attendance

        current_start = today - timedelta(days=29)
        previous_start = current_start - timedelta(days=30)
        base = Attendance.objects.filter(school=school)
        previous = cls._window_rate(base.filter(
            date__gte=previous_start, date__lt=current_start
        ))
        current = cls._window_rate(base.filter(
            date__gte=current_start, date__lte=today
        ))
        previous["period"] = "{} to {}".format(previous_start, current_start - timedelta(days=1))
        current["period"] = "{} to {}".format(current_start, today)
        return cls._comparison(
            "attendance", "Student attendance", current, previous,
            "attendance.Attendance",
            "Present and late records count as attended; excused records are excluded.",
        )

    @classmethod
    def _staff(cls, school, today):
        from attendance.models import StaffAttendance

        current_start = today - timedelta(days=29)
        previous_start = current_start - timedelta(days=30)
        base = StaffAttendance.objects.filter(school=school, staff__school=school)
        previous = cls._window_rate(base.filter(
            date__gte=previous_start, date__lt=current_start
        ))
        current = cls._window_rate(base.filter(
            date__gte=current_start, date__lte=today
        ))
        previous["period"] = "{} to {}".format(previous_start, current_start - timedelta(days=1))
        current["period"] = "{} to {}".format(current_start, today)
        return cls._comparison(
            "staff", "Staff attendance", current, previous,
            "attendance.StaffAttendance",
            "Present and late records count as attended; excused records are excluded.",
        )

    @staticmethod
    def _comparable_terms(school):
        from school.models import AcademicTerm

        latest = AcademicTerm.objects.filter(
            academic_year__school=school
        ).order_by("-end_date").first()
        if latest is None:
            return None, None
        previous = AcademicTerm.objects.filter(
            academic_year__school=school,
            name=latest.name,
            end_date__lt=latest.end_date,
        ).order_by("-end_date").first()
        return latest, previous

    @classmethod
    def _academics(cls, school):
        from assessments.models import TerminalResult

        latest, previous = cls._comparable_terms(school)
        if latest is None or previous is None:
            return cls._comparison(
                "academics", "Academic performance", {}, {},
                "assessments.TerminalResult",
                "Requires two recorded terms with the same term name.",
            )

        base = TerminalResult.objects.filter(
            school=school,
            student__school=school,
            status="COMPLETE",
            final_score__isnull=False,
        )
        current_rows = base.filter(academic_term=latest).values_list(
            "student_id", "subject", "final_score"
        )
        previous_rows = base.filter(academic_term=previous).values_list(
            "student_id", "subject", "final_score"
        )
        current_map = {(student_id, subject): float(score)
                       for student_id, subject, score in current_rows}
        previous_map = {(student_id, subject): float(score)
                        for student_id, subject, score in previous_rows}
        common = set(current_map).intersection(previous_map)
        if not common:
            current = {"rate": None, "count": 0, "period": latest.name}
            prior = {"rate": None, "count": 0, "period": previous.name}
        else:
            current_avg = sum(current_map[key] for key in common) / len(common)
            previous_avg = sum(previous_map[key] for key in common) / len(common)
            current = {
                "rate": round(current_avg, 1), "count": len(common),
                "period": "{} ({} to {})".format(latest.name, latest.start_date, latest.end_date),
            }
            prior = {
                "rate": round(previous_avg, 1), "count": len(common),
                "period": "{} ({} to {})".format(previous.name, previous.start_date, previous.end_date),
            }
        return cls._comparison(
            "academics", "Academic performance", current, prior,
            "assessments.TerminalResult (COMPLETE records)",
            "Compares only student-subject pairs with completed results in both same-named terms; "
            "draft and unmatched records are excluded.",
        )

    @classmethod
    def _finance(cls, school):
        from finance.models import Invoice

        latest, previous = cls._comparable_terms(school)
        if latest is None or previous is None:
            return cls._comparison(
                "finance", "Invoice settlement", {}, {},
                "finance.Invoice",
                "Requires invoices in two recorded terms with the same term name.",
            )

        base = Invoice.objects.filter(school=school).exclude(status="VOID")

        def invoice_window(term):
            rows = base.filter(academic_term=term)
            total = rows.count()
            paid = rows.filter(status="PAID").count()
            return {
                "rate": cls._rate(paid, total),
                "count": total,
                "period": "{} ({} to {})".format(term.name, term.start_date, term.end_date),
            }

        return cls._comparison(
            "finance", "Invoice settlement",
            invoice_window(latest), invoice_window(previous),
            "finance.Invoice (invoice counts, excluding void invoices)",
            "Compares the share of non-void invoices marked PAID; this is not a cash-collection or value-weighted measure.",
        )

    @classmethod
    def build(cls, school, permissions, today=None):
        today = today or localdate()
        checks = (
            ("attendance", "can_view_attendance", cls._attendance),
            ("academics", "can_view_student_results", cls._academics),
            ("finance", "can_view_finance", cls._finance),
            ("staff", "can_view_staff", cls._staff),
        )
        comparisons = []
        for key, permission_name, builder in checks:
            if not bool(getattr(permissions, permission_name, False)):
                comparisons.append({
                    "key": key,
                    "label": {
                        "attendance": "Student attendance",
                        "academics": "Academic performance",
                        "finance": "Invoice settlement",
                        "staff": "Staff attendance",
                    }[key],
                    "status": "restricted",
                    "direction": "restricted",
                    "current_rate": None,
                    "previous_rate": None,
                    "change_percentage_points": None,
                    "current_count": 0,
                    "previous_count": 0,
                    "current_period": "",
                    "previous_period": "",
                    "summary": "This comparison is not available for your role.",
                    "source": "Role permissions",
                    "note": "",
                })
                continue
            try:
                comparisons.append(builder(school, today) if key in ("attendance", "staff")
                                   else builder(school))
            except Exception:
                comparisons.append({
                    "key": key,
                    "label": {
                        "attendance": "Student attendance",
                        "academics": "Academic performance",
                        "finance": "Invoice settlement",
                        "staff": "Staff attendance",
                    }[key],
                    "status": "unavailable",
                    "direction": "unavailable",
                    "current_rate": None,
                    "previous_rate": None,
                    "change_percentage_points": None,
                    "current_count": 0,
                    "previous_count": 0,
                    "current_period": "",
                    "previous_period": "",
                    "summary": "The comparison could not be calculated from the available records.",
                    "source": "Authorized school records",
                    "note": "",
                })
        return {
            "comparisons": comparisons,
            "methodology": (
                "Attendance comparisons use adjacent 30-day windows. Academic and finance comparisons use "
                "the latest recorded term and the most recent earlier term with the same term name. "
                "Academic comparisons include only matched student-subject pairs with COMPLETE results in both terms. "
                "Restricted, missing and insufficient data are not converted to zero."
            ),
        }
