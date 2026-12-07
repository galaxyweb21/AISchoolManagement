from django.urls import path
from . import views

app_name = "core"

urlpatterns = [
    path("search/", views.global_search, name="search"),

    path("audit/", views.audit_home, name="audit_home"),
    path("audit/<str:model_key>/", views.audit_model, name="audit_model"),
    path("audit/<str:model_key>/<str:record_id>/", views.audit_record, name="audit_record"),
]