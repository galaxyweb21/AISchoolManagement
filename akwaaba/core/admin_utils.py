from django.apps import apps
from django.contrib import admin


def register_all(app_label):
    for model in apps.get_app_config(app_label).get_models():
        try:
            admin.site.register(model)
        except admin.sites.AlreadyRegistered:
            pass
