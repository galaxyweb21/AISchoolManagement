# Generated for Patch 24: scheduled school management reports.
import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("ai_engine", "0013_school_management_action_tracking"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="ScheduledSchoolReport",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("cadence", models.CharField(choices=[("WEEKLY", "Weekly"), ("MONTHLY", "Monthly")], max_length=10)),
                ("weekday", models.PositiveSmallIntegerField(default=0)),
                ("month_day", models.PositiveSmallIntegerField(default=1)),
                ("is_active", models.BooleanField(default=True)),
                ("next_run_at", models.DateTimeField()),
                ("last_run_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="scheduled_school_reports", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="scheduled_management_reports", to="school.school")),
            ],
            options={
                "ordering": ("next_run_at",),
                "indexes": [
                    models.Index(fields=["is_active", "next_run_at"], name="smr_schedule_due_idx"),
                    models.Index(fields=["school", "is_active"], name="smr_schedule_school_idx"),
                ],
            },
        ),
        migrations.CreateModel(
            name="SchoolManagementReportRun",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("status", models.CharField(choices=[("SUCCESS", "Sent"), ("FAILED", "Failed")], default="FAILED", max_length=10)),
                ("report_period_start", models.DateField()),
                ("report_period_end", models.DateField()),
                ("report_data", models.JSONField(blank=True, default=dict)),
                ("sent_to", models.EmailField(blank=True, default="", max_length=254)),
                ("error_message", models.CharField(blank=True, default="", max_length=500)),
                ("generated_at", models.DateTimeField(auto_now_add=True)),
                ("requested_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="school_management_report_runs", to=settings.AUTH_USER_MODEL)),
                ("schedule", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="runs", to="ai_engine.scheduledschoolreport")),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="management_report_runs", to="school.school")),
            ],
            options={
                "ordering": ("-generated_at",),
                "indexes": [
                    models.Index(fields=["school", "-generated_at"], name="smr_run_school_dt_idx"),
                    models.Index(fields=["schedule", "-generated_at"], name="smr_run_schedule_dt_idx"),
                ],
            },
        ),
    ]
