# Patch 26: school improvement execution and impact tracking.
import uuid

from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("ai_engine", "0015_school_improvement_planning"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.AddField(
            model_name="schoolimprovementprogress",
            name="evidence_reference",
            field=models.CharField(blank=True, default="", max_length=500),
        ),
        migrations.CreateModel(
            name="SchoolImprovementMilestone",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("title", models.CharField(max_length=220)),
                ("description", models.TextField(blank=True, default="")),
                ("due_date", models.DateField(blank=True, null=True)),
                ("status", models.CharField(choices=[
                    ("PENDING", "Pending"), ("IN_PROGRESS", "In progress"),
                    ("COMPLETED", "Completed"), ("CANCELLED", "Cancelled"),
                ], default="PENDING", max_length=12)),
                ("completion_note", models.TextField(blank=True, default="")),
                ("evidence_reference", models.CharField(blank=True, default="", max_length=500)),
                ("completed_at", models.DateTimeField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("completed_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="completed_school_improvement_milestones", to=settings.AUTH_USER_MODEL)),
                ("created_by", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.SET_NULL, related_name="created_school_improvement_milestones", to=settings.AUTH_USER_MODEL)),
                ("plan", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="milestones", to="ai_engine.schoolimprovementplan")),
            ],
            options={
                "ordering": ("due_date", "created_at"),
                "indexes": [
                    models.Index(fields=["plan", "status"], name="sip_mile_plan_status_idx"),
                    models.Index(fields=["due_date", "status"], name="sip_mile_due_status_idx"),
                ],
            },
        ),
    ]
