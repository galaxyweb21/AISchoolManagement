from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    MedicineViewSet, MedicineBatchViewSet, DispenseViewSet, StockLogViewSet,
    medicine_list, expiring_batches,
)

app_name = "pharmacy"

router = DefaultRouter()
router.register("medicines-api", MedicineViewSet, basename="medicine")
router.register("batches", MedicineBatchViewSet, basename="batch")
router.register("dispenses", DispenseViewSet, basename="dispense")
router.register("stock-logs", StockLogViewSet, basename="stock-log")

urlpatterns = [
    path("medicines/", medicine_list, name="medicine_list"),
    path("expiring/", expiring_batches, name="expiring"),
    path("api/", include(router.urls)),
]