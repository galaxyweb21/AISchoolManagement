from django.urls import path

from . import views

app_name = "ai_engine"
urlpatterns = [
    path("", views.command_center, name="command_center"),
    path("run/", views.run_analysis, name="run"),
    path("revenue/", views.revenue, name="revenue"),
    path("operations/", views.operations_view, name="operations"),
    path("operations/dispatch/", views.apply_housekeeping, name="dispatch"),
    path("sentiment/", views.sentiment, name="sentiment"),
    path("sentiment/analyze/", views.analyze_text, name="analyze_text"),
    path("sentiment/reanalyze/", views.reanalyze, name="reanalyze"),
    path("events/", views.event_planner, name="event_planner"),
    path("chat/", views.chat, name="chat"),
]
