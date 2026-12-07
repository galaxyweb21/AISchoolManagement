from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404
from rest_framework import viewsets, permissions

from .models import LabTest, LabOrder, LabResult
from .serializers import LabTestSerializer, LabOrderSerializer, LabResultSerializer
from core.permissions import IsStaffRole


class LabTestViewSet(viewsets.ModelViewSet):
    queryset = LabTest.objects.all()
    serializer_class = LabTestSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    search_fields = ["name", "code"]


class LabOrderViewSet(viewsets.ModelViewSet):
    queryset = LabOrder.objects.select_related("encounter", "test").all()
    serializer_class = LabOrderSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["status", "test", "encounter"]


class LabResultViewSet(viewsets.ModelViewSet):
    queryset = LabResult.objects.select_related("order").all()
    serializer_class = LabResultSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["order", "is_abnormal"]


@login_required
def order_list(request):
    orders = LabOrder.objects.select_related("encounter__patient", "test").order_by("-ordered_at")
    return render(request, "laboratory/order_list.html", {"orders": orders})


@login_required
def order_detail(request, pk):
    order = get_object_or_404(LabOrder, pk=pk)
    return render(request, "laboratory/order_detail.html", {"order": order})