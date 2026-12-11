"""School-scoped executive report generation and scheduled delivery."""
import calendar
import csv
import io
import logging
from datetime import date, datetime, time, timedelta

from django.conf import settings
from django.core.mail import EmailMessage
from django.db import transaction
from django.utils import timezone

from ai_engine.services.permissions import get_ai_permissions

logger = logging.getLogger(__name__)


class ManagementReportingService:
    """Build, export and deliver evidence-backed executive reports."""

    @staticmethod
    def can_access(user):
        permissions = get_ai_permissions(user)
        return bool(
            getattr(permissions, "can_view_school_reports", False)
            or getattr(permissions, "can_view_school_intelligence", False)
        )

    @staticmethod
    def next_run(cadence, weekday=0, month_day=1, now=None):
        """Return the next 09:00 local-time occurrence for a schedule."""
        now = now or timezone.now()
        if timezone.is_naive(now):
            now = timezone.make_aware(now, timezone.get_current_timezone())
        local_now = timezone.localtime(now)
        target_time = time(9, 0)

        if cadence == "WEEKLY":
            weekday = int(weekday)
            if weekday < 0 or weekday > 6:
                raise ValueError("Weekday must be between 0 and 6.")
            days_ahead = (weekday - local_now.weekday()) % 7
            candidate_date = local_now.date() + timedelta(days=days_ahead)
            candidate = timezone.make_aware(
                datetime.combine(candidate_date, target_time),
                timezone.get_current_timezone(),
            )
            if candidate <= local_now:
                candidate += timedelta(days=7)
            return candidate

        if cadence == "MONTHLY":
            month_day = int(month_day)
            if month_day < 1 or month_day > 28:
                raise ValueError("Monthly report day must be between 1 and 28.")
            year, month = local_now.year, local_now.month
            candidate = timezone.make_aware(
                datetime.combine(date(year, month, month_day), target_time),
                timezone.get_current_timezone(),
            )
            if candidate <= local_now:
                if month == 12:
                    year, month = year + 1, 1
                else:
                    month += 1
                candidate = timezone.make_aware(
                    datetime.combine(date(year, month, month_day), target_time),
                    timezone.get_current_timezone(),
                )
            return candidate

        raise ValueError("Unsupported report cadence.")

    @classmethod
    def build_snapshot(cls, school, user, today=None):
        if not school:
            raise ValueError("A school is required to generate a management report.")
        permissions = get_ai_permissions(user)
        if not (
            getattr(permissions, "can_view_school_reports", False)
            or getattr(permissions, "can_view_school_intelligence", False)
        ):
            raise PermissionError("Your role cannot access school-wide management reports.")

        from ai_engine.services.executive_command_center import ExecutiveCommandCenterService

        today = today or timezone.localdate()
        executive = ExecutiveCommandCenterService.build(
            school=school, permissions=permissions, today=today
        )
        # Store only JSON-safe aggregate evidence. Action titles, student names,
        # invoice details and other record-level data are deliberately excluded.
        return {
            "school_name": str(getattr(school, "name", "School")),
            "as_of": today.isoformat(),
            "period_start": (today - timedelta(days=29)).isoformat(),
            "period_end": today.isoformat(),
            "overall": executive.get("overall", {}),
            "domains": executive.get("domains", []),
            "alerts": executive.get("alerts", []),
            "data_gaps": executive.get("data_gaps", []),
            "action_summary": {
                key: int(executive.get("action_summary", {}).get(key, 0) or 0)
                for key in ("open", "overdue", "blocked", "completed_recently")
            },
            "benchmarking": executive.get("benchmarking", {}),
            "methodology": executive.get("methodology", ""),
        }

    @staticmethod
    def _csv_safe(value):
        value = "" if value is None else str(value)
        if value.startswith(("=", "+", "-", "@", "\t", "\r")):
            return "'" + value
        return value

    @classmethod
    def render_csv(cls, snapshot):
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["School management report"])
        writer.writerow(["School", cls._csv_safe(snapshot.get("school_name"))])
        writer.writerow(["As of", snapshot.get("as_of", "")])
        writer.writerow(["Reporting period", snapshot.get("period_start", ""), snapshot.get("period_end", "")])
        writer.writerow([])
        writer.writerow(["Executive indicator", "Score", "Status", "Available domains"])
        overall = snapshot.get("overall", {})
        writer.writerow([
            "School health", overall.get("score"), overall.get("status"),
            overall.get("available_domains"),
        ])
        writer.writerow([])
        writer.writerow(["Domain", "Status", "Score", "Display", "Evidence", "Source"])
        for item in snapshot.get("domains", []):
            writer.writerow([
                cls._csv_safe(item.get("label")), item.get("status"),
                item.get("score"), cls._csv_safe(item.get("display")),
                cls._csv_safe(item.get("detail")), cls._csv_safe(item.get("source")),
            ])
        writer.writerow([])
        writer.writerow(["Management actions", "Count"])
        for key, value in snapshot.get("action_summary", {}).items():
            writer.writerow([key.replace("_", " ").title(), value])
        writer.writerow([])
        writer.writerow(["Alert area", "Severity", "Message", "Evidence basis"])
        for item in snapshot.get("alerts", []):
            writer.writerow([
                cls._csv_safe(item.get("area")), item.get("severity"),
                cls._csv_safe(item.get("message")), cls._csv_safe(item.get("basis")),
            ])
        writer.writerow([])
        writer.writerow(["Benchmark", "Status", "Current", "Previous", "Change (pp)", "Summary", "Source"])
        for item in snapshot.get("benchmarking", {}).get("comparisons", []):
            writer.writerow([
                cls._csv_safe(item.get("label")), item.get("status"),
                item.get("current_rate"), item.get("previous_rate"),
                item.get("change_percentage_points"),
                cls._csv_safe(item.get("summary")), cls._csv_safe(item.get("source")),
            ])
        writer.writerow([])
        writer.writerow(["Methodology", cls._csv_safe(snapshot.get("methodology"))])
        return "\ufeff" + output.getvalue()

    @classmethod
    def render_pdf(cls, snapshot):
        """Render a compact PDF using the project's declared ReportLab dependency."""
        from reportlab.lib import colors
        from reportlab.lib.enums import TA_CENTER
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
        from reportlab.lib.units import mm
        from reportlab.platypus import (
            SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak,
        )
        from xml.sax.saxutils import escape

        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer, pagesize=A4, rightMargin=16 * mm, leftMargin=16 * mm,
            topMargin=16 * mm, bottomMargin=16 * mm,
            title="School Management Report",
        )
        styles = getSampleStyleSheet()
        styles.add(ParagraphStyle(
            name="ReportSubtitle", parent=styles["Normal"], alignment=TA_CENTER,
            textColor=colors.HexColor("#666666"), spaceAfter=10,
        ))
        styles.add(ParagraphStyle(
            name="SmallCell", parent=styles["BodyText"], fontSize=7.5, leading=9,
        ))
        story = [
            Paragraph(escape(snapshot.get("school_name", "School")), styles["Title"]),
            Paragraph("School Management Report", styles["Heading2"]),
            Paragraph(
                "As of {} · Period {} to {}".format(
                    escape(snapshot.get("as_of", "")),
                    escape(snapshot.get("period_start", "")),
                    escape(snapshot.get("period_end", "")),
                ),
                styles["ReportSubtitle"],
            ),
        ]
        overall = snapshot.get("overall", {})
        score = overall.get("score")
        score_text = "{} / 100".format(score) if score is not None else "Insufficient data"
        story.extend([
            Paragraph("Executive overview", styles["Heading2"]),
            Paragraph(
                "<b>School health indicator:</b> {} &nbsp;&nbsp; <b>Status:</b> {} "
                "&nbsp;&nbsp; <b>Available domains:</b> {}".format(
                    escape(str(score_text)), escape(str(overall.get("status", "Unknown"))),
                    escape(str(overall.get("available_domains", 0))),
                ),
                styles["BodyText"],
            ),
            Spacer(1, 5 * mm),
            Paragraph("Performance domains", styles["Heading2"]),
        ])
        domain_rows = [["Domain", "Status", "Score", "Evidence / source"]]
        for item in snapshot.get("domains", []):
            evidence = "{}<br/><font color='#666666'>{}</font>".format(
                escape(str(item.get("detail", ""))),
                escape(str(item.get("source", ""))),
            )
            domain_rows.append([
                Paragraph(escape(str(item.get("label", "")),), styles["SmallCell"]),
                Paragraph(escape(str(item.get("status", ""))), styles["SmallCell"]),
                Paragraph(escape(str(item.get("display", ""))), styles["SmallCell"]),
                Paragraph(evidence, styles["SmallCell"]),
            ])
        table = Table(domain_rows, colWidths=[34 * mm, 25 * mm, 27 * mm, 90 * mm], repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#946B1C")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D7D7D7")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F7F5F0")]),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]))
        story.extend([table, Spacer(1, 5 * mm)])

        actions = snapshot.get("action_summary", {})
        story.append(Paragraph("Management action register", styles["Heading2"]))
        story.append(Paragraph(
            "Open: {} &nbsp; Overdue: {} &nbsp; Blocked: {} &nbsp; Completed recently: {}".format(
                actions.get("open", 0), actions.get("overdue", 0),
                actions.get("blocked", 0), actions.get("completed_recently", 0),
            ), styles["BodyText"],
        ))
        story.append(Spacer(1, 4 * mm))
        story.append(Paragraph("Management attention items", styles["Heading2"]))
        alerts = snapshot.get("alerts", [])
        if alerts:
            for item in alerts:
                story.append(Paragraph(
                    "<b>{}</b> — {}".format(
                        escape(str(item.get("severity", "Information")).title()),
                        escape(str(item.get("message", ""))),
                    ), styles["BodyText"],
                ))
                story.append(Spacer(1, 2 * mm))
        else:
            story.append(Paragraph("No management attention items were reported for this period.", styles["BodyText"]))

        gaps = snapshot.get("data_gaps", [])
        story.append(Spacer(1, 3 * mm))
        story.append(Paragraph("Data coverage and limitations", styles["Heading2"]))
        if gaps:
            for gap in gaps:
                story.append(Paragraph(
                    "{} — {}".format(
                        escape(str(gap.get("area", ""))),
                        escape(str(gap.get("status", ""))),
                    ), styles["BodyText"],
                ))
        else:
            story.append(Paragraph("No restricted or insufficient-data domains were reported.", styles["BodyText"]))

        comparisons = snapshot.get("benchmarking", {}).get("comparisons", [])
        if comparisons:
            story.extend([Spacer(1, 4 * mm), Paragraph("Performance comparisons", styles["Heading2"])])
            rows = [["Area", "Status", "Current", "Previous", "Change (pp)"]]
            for item in comparisons:
                rows.append([
                    Paragraph(escape(str(item.get("label", ""))), styles["SmallCell"]),
                    Paragraph(escape(str(item.get("status", ""))), styles["SmallCell"]),
                    str(item.get("current_rate") if item.get("current_rate") is not None else "—"),
                    str(item.get("previous_rate") if item.get("previous_rate") is not None else "—"),
                    str(item.get("change_percentage_points") if item.get("change_percentage_points") is not None else "—"),
                ])
            comparison_table = Table(rows, colWidths=[47 * mm, 29 * mm, 27 * mm, 27 * mm, 30 * mm], repeatRows=1)
            comparison_table.setStyle(TableStyle([
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2C7A6D")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#D7D7D7")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
            ]))
            story.append(comparison_table)

        story.extend([
            Spacer(1, 6 * mm),
            Paragraph("Methodology", styles["Heading2"]),
            Paragraph(escape(str(snapshot.get("methodology", ""))), styles["SmallCell"]),
            Spacer(1, 3 * mm),
            Paragraph(
                "This report contains aggregate, role-authorized school information. "
                "Restricted or insufficient data is not treated as zero. "
                "It is an operational management report, not an official regulatory rating.",
                styles["SmallCell"],
            ),
        ])
        doc.build(story)
        return buffer.getvalue()

    @classmethod
    def run_due_schedules(cls, now=None, limit=100):
        """Claim due schedules and email their PDF to the schedule owner."""
        from ai_engine.models import ScheduledSchoolReport, SchoolManagementReportRun

        now = now or timezone.now()
        due_ids = list(
            ScheduledSchoolReport.objects.filter(
                is_active=True, next_run_at__lte=now
            ).order_by("next_run_at").values_list("pk", flat=True)[:limit]
        )
        results = {"processed": 0, "sent": 0, "failed": 0}
        for schedule_id in due_ids:
            with transaction.atomic():
                schedule = (
                    ScheduledSchoolReport.objects.select_for_update()
                    .select_related("school", "created_by")
                    .filter(pk=schedule_id, is_active=True, next_run_at__lte=now)
                    .first()
                )
                if not schedule:
                    continue
                run_at = schedule.next_run_at
                next_at = cls.next_run(
                    schedule.cadence, schedule.weekday, schedule.month_day, now=now
                )
                schedule.last_run_at = now
                schedule.next_run_at = next_at
                schedule.save(update_fields=["last_run_at", "next_run_at", "updated_at"])
                run = SchoolManagementReportRun.objects.create(
                    school=schedule.school,
                    schedule=schedule,
                    requested_by=schedule.created_by,
                    status="FAILED",
                    report_period_start=timezone.localdate(now) - timedelta(days=29),
                    report_period_end=timezone.localdate(now),
                )

            results["processed"] += 1
            try:
                user = schedule.created_by
                if not user or not getattr(user, "is_active", True):
                    raise ValueError("The schedule owner is no longer an active user.")
                recipient = (getattr(user, "email", "") or "").strip()
                if not recipient:
                    raise ValueError("The schedule owner has no email address.")
                snapshot = cls.build_snapshot(schedule.school, user, today=timezone.localdate(now))
                pdf = cls.render_pdf(snapshot)
                sender = getattr(settings, "DEFAULT_FROM_EMAIL", "") or None
                if not sender:
                    raise ValueError("DEFAULT_FROM_EMAIL is not configured.")
                email = EmailMessage(
                    subject="{} – School Management Report".format(snapshot["school_name"]),
                    body=(
                        "Your scheduled school management report is attached. "
                        "It contains aggregate information permitted by your current role."
                    ),
                    from_email=sender,
                    to=[recipient],
                )
                email.attach(
                    "school-management-report-{}.pdf".format(timezone.localdate(now).isoformat()),
                    pdf,
                    "application/pdf",
                )
                email.send(fail_silently=False)
                run.report_data = snapshot
                run.sent_to = recipient
                run.status = "SUCCESS"
                run.error_message = ""
                run.save(update_fields=["report_data", "sent_to", "status", "error_message"])
                results["sent"] += 1
            except Exception as exc:
                logger.exception("Scheduled school report delivery failed (run=%s)", run.pk)
                run.status = "FAILED"
                run.error_message = str(exc)[:500]
                run.save(update_fields=["status", "error_message"])
                results["failed"] += 1
        return results
