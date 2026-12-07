from django.urls import path

from . import views, views_i18n

app_name = "core"
urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("healthz/", views.healthz, name="healthz"),
    path("version/", views_i18n.version, name="version"),
    path("set-language/", views_i18n.set_language, name="set_language"),
    path("languages/", views_i18n.languages, name="languages"),
    path("languages/save/", views_i18n.translation_save, name="translation_save"),
    path("languages/export/", views_i18n.translation_export, name="translation_export"),
    path("languages/import/", views_i18n.translation_import, name="translation_import"),
]
