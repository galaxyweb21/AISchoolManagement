from django.urls import path
from . import views

app_name = "notifications"

urlpatterns = [
    path("", views.inbox, name="inbox"),
    path("mark-all-read/", views.mark_all_read, name="mark_all_read"),
    path("<uuid:pk>/", views.detail, name="detail"),
]