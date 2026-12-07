from django.urls import path

from core.crud import crud_urls

from . import views, wizard

app_name = "event"
urlpatterns = crud_urls(views.CFGS) + [
    path("events/book/", wizard.wizard, name="event_wizard"),
    path("events/book/venues/", wizard.api_venues, name="api_venues"),
    path("events/book/quote/", wizard.api_quote, name="api_quote"),
    path("events/book/submit/", wizard.api_submit, name="api_submit"),
    path("events/<int:pk>/", views.event_detail, name="event_detail"),
    path("events/<int:pk>/checklist/", views.generate_checklist, name="generate_checklist"),
    path("events/<int:pk>/invoice/", views.event_invoice, name="event_invoice"),
]
