from django.urls import path

from core.crud import crud_urls

from . import views

app_name = "notifications"
urlpatterns = crud_urls(views.CFGS) + [
    path("feed/", views.feed, name="feed"),
    path("read/", views.mark_read, name="read"),
    path("inbox/", views.inbox, name="inbox"),
    path("open/<int:pk>/", views.open_item, name="open"),
    path("emails/<int:pk>/retry/", views.retry_email, name="retry_email"),
]
