# Generated for Patch 19: persistent school management action tracking.
import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("ai_engine", "0012_intervention_academic_result_tracking"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="SchoolManagementAction",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("domain", models.CharField(choices=[("attendance", "Attendance"), ("academics", "Academics"), ("finance", "Finance"), ("staff", "Staff"), ("operations", "Operations"), ("general", "General")], default="general", max_length=20)),
                ("title", models.CharField(max_length=220)),
                ("description", models.TextField()),
                ("priority", models.CharField(choices=[("LOW", "Low"), ("MEDIUM", "Medium"), ("HIGH", "High"), ("CRITICAL", "Critical")], default="MEDIUM", max_length=10)),
                ("status", models.CharField(choices=[("PENDING", "Pending"), ("IN_PROGRESS", "In Progress"), ("BLOCKED", "Blocked"), ("COMPLETED", "Completed"), ("CANCELLED", "Cancelled")], default="PENDING", max_length=12)),
                ("origin", models.CharField(choices=[("MANUAL", "Manually created"), ("COPILOT_REVIEWED", "Reviewed Copilot recommendation")], default="MANUAL", max_length=20)),
                ("evidence_summary", models.TextField(blank=True, default="")),
                ("source_reference", models.CharField(blank=True, default="", max_length=255)),
                ("success_measure", models.TextField(blank=True, default="")),
                ("due_date", models.DateField(blank=True, null=True)),
                ("review_date", models.DateField(blank=True, null=True)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_school_management_actions", to=settings.AUTH_USER_MODEL)),
                ("updated_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="updated_school_management_actions", to=settings.AUTH_USER_MODEL)),
                ("assigned_to", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="assigned_school_management_actions", to=settings.AUTH_USER_MODEL)),
                ("school", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="management_actions", to="school.school")),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.AddIndex(
            model_name="schoolmanagementaction",
            index=models.Index(fields=["school", "status"], name="sma_school_status_idx"),
        ),
        migrations.AddIndex(
            model_name="schoolmanagementaction",
            index=models.Index(fields=["school", "domain"], name="sma_school_domain_idx"),
        ),
        migrations.AddIndex(
            model_name="schoolmanagementaction",
            index=models.Index(fields=["assigned_to", "status"], name="sma_assignee_status_idx"),
        ),
        migrations.AddIndex(
            model_name="schoolmanagementaction",
            index=models.Index(fields=["due_date", "status"], name="sma_due_status_idx"),
        ),
        migrations.CreateModel(
            name="SchoolManagementActionUpdate",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("event_type", models.CharField(choices=[("CREATED", "Action created"), ("PROGRESS", "Progress update"), ("STATUS", "Status changed"), ("ASSIGNMENT", "Assignment changed"), ("SCHEDULE", "Schedule changed")], default="PROGRESS", max_length=12)),
                ("note", models.TextField()),
                ("previous_status", models.CharField(blank=True, default="", max_length=12)),
                ("new_status", models.CharField(blank=True, default="", max_length=12)),
                ("evidence_reference", models.CharField(blank=True, default="", max_length=500)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("action", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="updates", to="ai_engine.schoolmanagementaction")),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="school_management_action_updates", to=settings.AUTH_USER_MODEL)),
            ],
            options={"ordering": ("-created_at",)},
        ),
        migrations.AddIndex(
            model_name="schoolmanagementactionupdate",
            index=models.Index(fields=["action", "-created_at"], name="sma_update_action_dt_idx"),
        ),
    ]
