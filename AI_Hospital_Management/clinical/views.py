from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages as dj_messages
from django.utils import timezone

from rest_framework import viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Encounter, Diagnosis, Prescription, VitalSign
from .serializers import (
    EncounterSerializer, DiagnosisSerializer,
    PrescriptionSerializer, VitalSignSerializer,
)
from .forms import EncounterForm, DiagnosisForm, PrescriptionForm, VitalSignForm
from core.permissions import IsStaffRole
from core.pdf import render_pdf, pdf_response
from appointments.models import Appointment
from billing.services import create_invoice_for_encounter


# =========================
# DRF API ViewSets
# =========================

class EncounterViewSet(viewsets.ModelViewSet):
    queryset = Encounter.objects.select_related("patient", "doctor__user").all()
    serializer_class = EncounterSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["encounter_type", "doctor", "patient"]
    search_fields = ["chief_complaint", "patient__first_name", "patient__last_name"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role == "DOCTOR":
            return qs.filter(doctor__user=self.request.user)
        return qs

    @action(detail=True, methods=["post"])
    def close(self, request, pk=None):
        enc = self.get_object()
        enc.closed_at = timezone.now()
        enc.save(update_fields=["closed_at"])
        return Response(self.get_serializer(enc).data)


class DiagnosisViewSet(viewsets.ModelViewSet):
    queryset = Diagnosis.objects.all()
    serializer_class = DiagnosisSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["encounter", "icd10_code", "is_primary"]


class PrescriptionViewSet(viewsets.ModelViewSet):
    queryset = Prescription.objects.all()
    serializer_class = PrescriptionSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["encounter", "medicine_name"]


class VitalSignViewSet(viewsets.ModelViewSet):
    queryset = VitalSign.objects.all()
    serializer_class = VitalSignSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["encounter"]


# =========================
# HTML Views
# =========================

@login_required
def encounter_list(request):
    qs = Encounter.objects.select_related("patient", "doctor__user").order_by("-started_at")
    if request.user.role == "DOCTOR":
        qs = qs.filter(doctor__user=request.user)
    return render(request, "clinical/encounter_list.html", {"encounters": qs})


@login_required
def encounter_detail(request, pk):
    enc = get_object_or_404(Encounter, pk=pk)
    return render(request, "clinical/encounter_detail.html", {
        "encounter": enc,
        "diagnosis_form": DiagnosisForm(),
        "prescription_form": PrescriptionForm(),
        "vitals_form": VitalSignForm(),
    })


@login_required
def encounter_create(request, appointment_id=None):
    appointment = None
    if appointment_id:
        appointment = get_object_or_404(Appointment, pk=appointment_id)

    if request.method == "POST":
        form = EncounterForm(request.POST)
        if form.is_valid():
            enc = form.save(commit=False)
            if appointment:
                enc.appointment = appointment
            enc.save()
            dj_messages.success(request, "Encounter started.")
            return redirect("clinical:encounter_detail", pk=enc.id)
    else:
        initial = {}
        if appointment:
            initial = {"patient": appointment.patient, "doctor": appointment.doctor}
        form = EncounterForm(initial=initial)

    return render(request, "clinical/encounter_form.html", {"form": form})


@login_required
def add_diagnosis(request, pk):
    enc = get_object_or_404(Encounter, pk=pk)
    if request.method == "POST":
        form = DiagnosisForm(request.POST)
        if form.is_valid():
            dx = form.save(commit=False)
            dx.encounter = enc
            dx.save()
            dj_messages.success(request, "Diagnosis added.")
    return redirect("clinical:encounter_detail", pk=pk)


@login_required
def add_prescription(request, pk):
    enc = get_object_or_404(Encounter, pk=pk)
    if request.method == "POST":
        form = PrescriptionForm(request.POST)
        if form.is_valid():
            rx = form.save(commit=False)
            rx.encounter = enc

            # THE AI INVISIBLE DOCTOR CHECK
            from pharmacy.models import Medicine
            try:
                med = Medicine.objects.get(name=rx.medicine_name)
                total_stock = sum(b.quantity for b in med.batches.all())
                if total_stock <= 0:
                    dj_messages.error(request, f"WARNING: {med.name} is currently OUT OF STOCK in the pharmacy.")
                    # We still save it, because the doctor might want the patient to buy it elsewhere,
                    # but the warning is explicit.
                elif total_stock < 20:
                    dj_messages.warning(request, f"NOTICE: {med.name} is running low (Only {total_stock} left).")
            except Medicine.DoesNotExist:
                pass  # If it's a free-text medicine not in inventory

            rx.save()
            dj_messages.success(request, "Prescription added.")
    return redirect("clinical:encounter_detail", pk=pk)


@login_required
def add_vitals(request, pk):
    enc = get_object_or_404(Encounter, pk=pk)
    if request.method == "POST":
        form = VitalSignForm(request.POST)
        if form.is_valid():
            v = form.save(commit=False)
            v.encounter = enc
            v.recorded_by = request.user
            v.save()
            dj_messages.success(request, "Vitals recorded.")
    return redirect("clinical:encounter_detail", pk=pk)


@login_required
def close_encounter(request, pk):
    enc = get_object_or_404(Encounter, pk=pk)
    enc.closed_at = timezone.now()
    enc.save(update_fields=["closed_at"])

    if not enc.invoices.exists():
        invoice = create_invoice_for_encounter(enc)
        dj_messages.success(request, f"Encounter closed. Invoice #{str(invoice.id)[:8]} created.")
    else:
        dj_messages.success(request, "Encounter closed.")
    return redirect("clinical:encounter_detail", pk=pk)


@login_required
def encounter_print(request, pk):
    enc = get_object_or_404(Encounter, pk=pk)
    return render(request, "clinical/encounter_print.html", {"encounter": enc})


@login_required
def encounter_pdf(request, pk):
    enc = get_object_or_404(Encounter, pk=pk)
    pdf = render_pdf("pdf/prescription.html", {"encounter": enc})
    filename = f"prescription-{enc.patient.mrn}-{enc.id}.pdf"
    return pdf_response(pdf, filename)