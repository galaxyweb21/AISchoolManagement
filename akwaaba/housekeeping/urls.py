from django.urls import path

from core.crud import crud_urls

from . import views

app_name = "housekeeping"
urlpatterns = crud_urls(views.CFGS) + [
    path("tasks/<int:pk>/start/", views.start, name="start"),
    path("tasks/<int:pk>/complete/", views.complete, name="complete"),
]
