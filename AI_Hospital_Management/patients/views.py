from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages as dj_messages
from rest_framework import viewsets, permissions

from .models import Patient, EmergencyContact
from .serializers import PatientSerializer, EmergencyContactSerializer
from .forms import PatientForm
from core.permissions import IsStaffRole

from django.http import HttpResponse
from .utils import generate_qr_png, find_duplicate_patients


# =========================
# DRF API ViewSets
# =========================

@login_required
def patient_qr(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    img = generate_qr_png(patient.qr_payload)
    return HttpResponse(img.read(), content_type="image/png")


class PatientViewSet(viewsets.ModelViewSet):
    queryset = Patient.objects.all().order_by("last_name", "first_name")
    serializer_class = PatientSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["gender", "blood_group", "is_active"]
    search_fields = ["first_name", "last_name", "mrn", "phone", "national_id"]
    ordering_fields = ["last_name", "created_at"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == "PATIENT":
            return qs.filter(user=user)
        return qs


class EmergencyContactViewSet(viewsets.ModelViewSet):
    queryset = EmergencyContact.objects.select_related("patient").all()
    serializer_class = EmergencyContactSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["patient"]


# =========================
# HTML Views
# =========================

@login_required
def html_list(request):
    patients = Patient.objects.all().order_by("-created_at")
    return render(request, "patients/list.html", {"patients": patients})


@login_required
def html_detail(request, pk):
    patient = get_object_or_404(Patient, pk=pk)
    return render(request, "patients/detail.html", {"patient": patient})


@login_required
def html_create(request):
    duplicates = []
    if request.method == "POST":
        form = PatientForm(request.POST)
        if form.is_valid():
            data = form.cleaned_data
            duplicates = find_duplicate_patients(
                data["first_name"], data["last_name"], data["date_of_birth"]
            )
            if duplicates.exists() and request.POST.get("confirm_duplicate") != "1":
                dj_messages.warning(
                    request,
                    "Possible duplicate patient(s) found. Review and submit again to confirm.",
                )
                return render(request, "patients/form.html", {
                    "form": form, "mode": "create", "duplicates": duplicates,
                })
            p = form.save()
            dj_messages.success(request, f"Patient {p.full_name} created.")
            return redirect("patients:detail", pk=p.id)
    else:
        form = PatientForm()
    return render(request, "patients/form.html", {"form": form, "mode": "create"})