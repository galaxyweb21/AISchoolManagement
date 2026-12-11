from django.urls import path

from core.crud import crud_urls

from . import views

app_name = "billing"
urlpatterns = crud_urls(views.CFGS) + [
    path("invoices/<int:pk>/", views.invoice_detail, name="invoice_detail"),
    path("invoices/<int:pk>/pdf/", views.invoice_pdf, name="invoice_pdf"),
    path("receipts/<int:pk>/pdf/", views.receipt_pdf, name="receipt_pdf"),
    path("receipts/verify/<str:token>/", views.receipt_verify, name="receipt_verify"),
    path("invoices/<int:pk>/pay/", views.pay_online, name="pay_online"),
    path("invoices/<int:pk>/email/", views.email_invoice, name="email_invoice"),
    path("late-policy/<int:pk>/", views.policy_detail, name="policy_detail"),
    path("paystack/demo/<str:reference>/", views.paystack_demo, name="paystack_demo"),
    path("paystack/callback/", views.paystack_callback, name="paystack_callback"),
    path("paystack/webhook/", views.paystack_webhook, name="paystack_webhook"),
    path("api/invoices/<int:pk>/details/", views.api_invoice_details, name="api_invoice_details"),
]