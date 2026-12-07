from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import LabTestViewSet, LabOrderViewSet, LabResultViewSet, order_list, order_detail

app_name = "laboratory"

router = DefaultRouter()
router.register("tests", LabTestViewSet, basename="test")
router.register("orders-api", LabOrderViewSet, basename="order")
router.register("results", LabResultViewSet, basename="result")

urlpatterns = [
    # HTML
    path("orders/", order_list, name="order_list"),
    path("orders/<uuid:pk>/", order_detail, name="order_detail"),

    # API
    path("api/", include(router.urls)),
]