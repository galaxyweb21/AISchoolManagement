from django.urls import path

from core.crud import crud_urls

from . import views, wizard

app_name = "hospitality"
urlpatterns = [u for u in crud_urls(views.CFGS)] + [
    path("booking/new/", wizard.wizard, name="booking_wizard"),
    path("booking/availability/", wizard.api_availability, name="api_availability"),
    path("booking/quote/", wizard.api_quote, name="api_quote"),
    path("booking/submit/", wizard.api_submit, name="api_submit"),
    path("reservations/<int:pk>/check-in/", wizard.check_in, name="check_in"),
    path("reservations/<int:pk>/check-out/", wizard.check_out, name="check_out"),
    path("reservations/<int:pk>/checkout/", wizard.checkout_page, name="checkout_page"),
    path("reservations/<int:pk>/approve-late/", wizard.approve_late, name="approve_late"),
    path("reservations/<int:pk>/waive-late/", wizard.waive_late, name="waive_late"),
    path("reservations/<int:pk>/bill-services/", wizard.bill_services, name="bill_services"),
]
