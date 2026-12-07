import os
from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "AI_Hospital_Management.settings")

app = Celery("AI_Hospital_Management")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.autodiscover_tasks()