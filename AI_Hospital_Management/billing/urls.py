from django.urls import path, include
from rest_framework.routers import DefaultRouter

from .views import (
    InvoiceViewSet, InvoiceItemViewSet, PaymentViewSet, InsuranceClaimViewSet,
    invoice_list, invoice_detail, invoice_pdf,
)
from .stripe_gateway import stripe_checkout, stripe_success, stripe_webhook

app_name = "billing"

router = DefaultRouter()
router.register("invoices-api", InvoiceViewSet, basename="invoice")
router.register("invoice-items", InvoiceItemViewSet, basename="invoice-item")
router.register("payments", PaymentViewSet, basename="payment")
router.register("claims", InsuranceClaimViewSet, basename="claim")

urlpatterns = [
    # HTML
    path("invoices/", invoice_list, name="invoice_list"),
    path("invoices/<uuid:pk>/", invoice_detail, name="invoice_detail"),
    path("invoices/<uuid:pk>/pdf/", invoice_pdf, name="invoice_pdf"),

    # Stripe online payments
    path("invoices/<uuid:pk>/pay/", stripe_checkout, name="stripe_checkout"),
    path("invoices/<uuid:pk>/pay/success/", stripe_success, name="stripe_success"),
    path("stripe/webhook/", stripe_webhook, name="stripe_webhook"),

    # API
    path("api/", include(router.urls)),
]