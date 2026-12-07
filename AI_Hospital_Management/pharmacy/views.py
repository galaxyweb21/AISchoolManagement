from django.contrib.auth.decorators import login_required
from django.shortcuts import render

from .models import Medicine, MedicineBatch, Dispense, StockLog
from .serializers import (
    MedicineSerializer, MedicineBatchSerializer,
    DispenseSerializer, StockLogSerializer,
)
from core.permissions import IsStaffRole

from datetime import timedelta
from django.utils import timezone

from django.core.exceptions import ValidationError
from rest_framework import viewsets, permissions, status
from rest_framework.response import Response


@login_required
def expiring_batches(request):
    horizon = timezone.localdate() + timedelta(days=90)
    batches = MedicineBatch.objects.filter(
        expiry_date__lte=horizon
    ).select_related("medicine").order_by("expiry_date")
    return render(request, "pharmacy/expiring.html", {"batches": batches})


class MedicineViewSet(viewsets.ModelViewSet):
    queryset = Medicine.objects.prefetch_related("batches").all()
    serializer_class = MedicineSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["category"]
    search_fields = ["name", "generic_name"]


class MedicineBatchViewSet(viewsets.ModelViewSet):
    queryset = MedicineBatch.objects.select_related("medicine").all()
    serializer_class = MedicineBatchSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["medicine"]


class DispenseViewSet(viewsets.ModelViewSet):
    queryset = Dispense.objects.all()
    serializer_class = DispenseSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]

    def create(self, request, *args, **kwargs):
        try:
            return super().create(request, *args, **kwargs)
        except ValidationError as e:
            return Response(
                {"error": e.messages[0]},
                status=status.HTTP_400_BAD_REQUEST
            )


class StockLogViewSet(viewsets.ModelViewSet):
    queryset = StockLog.objects.all()
    serializer_class = StockLogSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["batch", "reason"]


@login_required
def medicine_list(request):
    medicines = Medicine.objects.prefetch_related("batches").order_by("name")
    return render(request, "pharmacy/medicine_list.html", {"medicines": medicines})