from django.contrib import messages as dj_messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.utils import timezone
from rest_framework import viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response

from core.permissions import IsStaffRole
from .models import Ward, Bed, Admission, BedTransfer, DischargeSummary
from .serializers import (
    WardSerializer, BedSerializer, AdmissionSerializer,
    BedTransferSerializer, DischargeSummarySerializer,
)

# =========================
# DRF API ViewSets
# =========================


class WardViewSet(viewsets.ModelViewSet):
    queryset = Ward.objects.all()
    serializer_class = WardSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["ward_type", "is_active"]


class BedViewSet(viewsets.ModelViewSet):
    queryset = Bed.objects.select_related("ward").all()
    serializer_class = BedSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["ward", "status", "bed_type"]


class AdmissionViewSet(viewsets.ModelViewSet):
    queryset = Admission.objects.select_related("patient", "bed__ward", "admitting_doctor__user").all()
    serializer_class = AdmissionSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["status", "admission_type", "bed__ward"]
    search_fields = ["patient__first_name", "patient__last_name", "patient__mrn"]
    ordering_fields = ["admitted_at"]

    @action(detail=True, methods=["post"])
    def discharge(self, request, pk=None):
        admission = self.get_object()
        admission.discharge()
        return Response(self.get_serializer(admission).data)


class BedTransferViewSet(viewsets.ModelViewSet):
    queryset = BedTransfer.objects.select_related("admission", "from_bed", "to_bed").all()
    serializer_class = BedTransferSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]

    def perform_create(self, serializer):
        transfer = serializer.save(transferred_by=self.request.user)
        admission = transfer.admission
        old_bed = transfer.from_bed
        new_bed = transfer.to_bed
        admission.bed = new_bed
        admission.save(update_fields=["bed", "updated_at"])
        if old_bed:
            old_bed.status = Bed.Status.CLEANING
            old_bed.save(update_fields=["status"])
        new_bed.status = Bed.Status.OCCUPIED
        new_bed.save(update_fields=["status"])


class DischargeSummaryViewSet(viewsets.ModelViewSet):
    queryset = DischargeSummary.objects.select_related("admission").all()
    serializer_class = DischargeSummarySerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]

    def perform_create(self, serializer):
        serializer.save(prepared_by=self.request.user)


# =========================
# HTML Views
# =========================


@login_required
def ward_board(request):
    """Visual bed/ward occupancy board for staff."""
    wards = Ward.objects.filter(is_active=True).prefetch_related("beds")
    return render(request, "inpatient/ward_board.html", {"wards": wards})


@login_required
def admission_list(request):
    admissions = (
        Admission.objects.select_related("patient", "bed__ward")
        .filter(status=Admission.Status.ADMITTED)
        .order_by("-admitted_at")
    )
    q = request.GET.get("q", "").strip()
    if q:
        admissions = admissions.filter(patient__first_name__icontains=q) | admissions.filter(
            patient__last_name__icontains=q
        )
    return render(request, "inpatient/admission_list.html", {"admissions": admissions, "q": q})


@login_required
def admission_detail(request, pk):
    admission = get_object_or_404(
        Admission.objects.select_related("patient", "bed__ward", "admitting_doctor__user"), pk=pk
    )
    return render(request, "inpatient/admission_detail.html", {"admission": admission})


@login_required
def admission_discharge(request, pk):
    admission = get_object_or_404(Admission, pk=pk)
    if request.method == "POST":
        admission.discharge()
        dj_messages.success(request, f"{admission.patient.full_name} discharged. Bed {admission.bed} released for cleaning.")
        return redirect("inpatient:admission_list")
    return render(request, "inpatient/admission_discharge_confirm.html", {"admission": admission})
