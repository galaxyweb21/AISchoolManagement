# Generated for Patch 25: school improvement planning.
import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    dependencies = [
        ("ai_engine", "0014_scheduled_school_management_reports"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SchoolImprovementPlan",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("domain", models.CharField(choices=[
                    ("attendance", "Attendance"), ("academics", "Academics"),
                    ("finance", "Finance"), ("staff", "Staff"),
                    ("operations", "Operations"), ("general", "General"),
                ], default="general", max_length=20)),
                ("title", models.CharField(max_length=220)),
                ("problem_statement", models.TextField()),
                ("objective", models.TextField()),
                ("evidence_summary", models.TextField(blank=True, default="")),
                ("source_reference", models.CharField(blank=True, default="", max_length=255)),
                ("baseline_value", models.DecimalField(blank=True, decimal_places=2, max_digits=8, null=True)),
                ("target_value", models.DecimalField(blank=True, decimal_places=2, max_digits=8, null=True)),
                ("current_value", models.DecimalField(blank=True, decimal_places=2, max_digits=8, null=True)),
                ("measurement_unit", models.CharField(blank=True, default="%", max_length=30)),
                ("success_measure", models.TextField()),
                ("priority", models.CharField(choices=[
                    ("LOW", "Low"), ("MEDIUM", "Medium"),
                    ("HIGH", "High"), ("CRITICAL", "Critical"),
                ], default="MEDIUM", max_length=10)),
                ("status", models.CharField(choices=[
                    ("DRAFT", "Draft"), ("APPROVED", "Approved"),
                    ("IN_PROGRESS", "In progress"), ("ON_HOLD", "On hold"),
                    ("COMPLETED", "Completed"), ("CANCELLED", "Cancelled"),
                ], default="DRAFT", max_length=12)),
                ("progress_percent", models.PositiveSmallIntegerField(default=0)),
                ("start_date", models.DateField(default=django.utils.timezone.now)),
                ("target_date", models.DateField(blank=True, null=True)),
                ("review_date", models.DateField(blank=True, null=True)),
                ("approved_at", models.DateTimeField(blank=True, null=True)),
                ("approved_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="approved_school_improvement_plans", to=settings.AUTH_USER_MODEL)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_school_improvement_plans", to=settings.AUTH_USER_MODEL)),
                ("management_action", models.OneToOneField(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="improvement_plan", to="ai_engine.schoolmanagementaction")),
                ("owner", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="owned_school_improvement_plans", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="improvement_plans", to="school.school")),
            ],
            options={
                "ordering": ("-updated_at", "-created_at"),
                "indexes": [
                    models.Index(fields=["school", "status"], name="sip_school_status_idx"),
                    models.Index(fields=["school", "domain"], name="sip_school_domain_idx"),
                    models.Index(fields=["owner", "status"], name="sip_owner_status_idx"),
                    models.Index(fields=["target_date", "status"], name="sip_target_status_idx"),
                ],
            },
        ),
        migrations.AddField(
            model_name="schoolimprovementplan",
            name="created_at",
            field=models.DateTimeField(auto_now_add=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.AddField(
            model_name="schoolimprovementplan",
            name="updated_at",
            field=models.DateTimeField(auto_now=True, default=django.utils.timezone.now),
            preserve_default=False,
        ),
        migrations.CreateModel(
            name="SchoolImprovementProgress",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("progress_percent", models.PositiveSmallIntegerField()),
                ("current_value", models.DecimalField(blank=True, decimal_places=2, max_digits=8, null=True)),
                ("update_note", models.TextField()),
                ("next_step", models.TextField(blank=True, default="")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("plan", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="progress_entries", to="ai_engine.schoolimprovementplan")),
                ("recorded_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="school_improvement_progress_entries", to=settings.AUTH_USER_MODEL)),
            ],
            options={
                "ordering": ("-created_at",),
                "indexes": [
                    models.Index(fields=["plan", "-created_at"], name="sip_progress_plan_dt_idx"),
                ],
            },
        ),
    ]
