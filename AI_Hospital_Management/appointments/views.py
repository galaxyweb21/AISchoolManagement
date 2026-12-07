from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib import messages as dj_messages
from rest_framework import viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Availability, Appointment, Triage
from .serializers import AvailabilitySerializer, AppointmentSerializer, TriageSerializer
from .forms import AppointmentForm
from core.permissions import IsStaffRole
from .ai_triage import predict_acuity
from django.db.models import Q


# =========================
# DRF API ViewSets
# =========================

class AvailabilityViewSet(viewsets.ModelViewSet):
    queryset = Availability.objects.select_related("doctor").all()
    serializer_class = AvailabilitySerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["doctor", "weekday"]


class AppointmentViewSet(viewsets.ModelViewSet):
    queryset = Appointment.objects.select_related("patient", "doctor__user").all()
    serializer_class = AppointmentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status", "doctor", "patient"]
    search_fields = ["patient__first_name", "patient__last_name", "reason"]
    ordering_fields = ["scheduled_at", "created_at"]

    def get_queryset(self):
        qs = super().get_queryset()
        user = self.request.user
        if user.role == "PATIENT":
            return qs.filter(patient__user=user)
        if user.role == "DOCTOR":
            return qs.filter(doctor__user=user)
        return qs

    @action(detail=True, methods=["post"], permission_classes=[IsStaffRole])
    def cancel(self, request, pk=None):
        appt = self.get_object()
        appt.status = Appointment.Status.CANCELLED
        appt.save(update_fields=["status"])
        return Response(self.get_serializer(appt).data)


# appointments/views.py
class TriageViewSet(viewsets.ModelViewSet):
    queryset = Triage.objects.select_related("appointment").all()
    serializer_class = TriageSerializer
    permission_classes = [permissions.IsAuthenticated, IsStaffRole]
    filterset_fields = ["acuity", "appointment"]

    def perform_create(self, serializer):
        # 1. Safely get data (provide empty defaults if missing)
        structured = self.request.data.get("structured_symptoms", {})
        symptoms_text = self.request.data.get("symptoms", "")
        vitals_dict = self.request.data.get("vitals", {})

        # 2. AI Logic
        if "acuity" not in self.request.data or not self.request.data["acuity"]:
            ai_acuity = predict_acuity(structured)
            serializer.save(
                acuity=ai_acuity,
                structured_symptoms=structured,
                symptoms=symptoms_text,
                vitals=vitals_dict
            )
        else:
            serializer.save(
                structured_symptoms=structured,
                symptoms=symptoms_text,
                vitals=vitals_dict
            )


# =========================
# HTML Views
# =========================

@login_required
def html_list(request):
    qs = Appointment.objects.select_related("patient", "doctor__user").order_by("-scheduled_at")

    q = request.GET.get("q")
    status = request.GET.get("status")
    date_str = request.GET.get("date")
    if q:
        qs = qs.filter(
            Q(patient__first_name__icontains=q) |
            Q(patient__last_name__icontains=q) |
            Q(reason__icontains=q)
        )
    if status:
        qs = qs.filter(status=status)
    if date_str:
        qs = qs.filter(scheduled_at__date=date_str)

    return render(request, "appointments/list.html", {"appointments": qs})


@login_required
def html_create(request):
    if request.method == "POST":
        form = AppointmentForm(request.POST)
        if form.is_valid():
            appt = form.save()
            dj_messages.success(request, "Appointment created.")
            return redirect("appointments:list")
    else:
        form = AppointmentForm()
    return render(request, "appointments/form.html", {"form": form, "mode": "create"})


@login_required
def html_detail(request, pk):
    appt = get_object_or_404(Appointment, pk=pk)
    return render(request, "appointments/detail.html", {"appointment": appt})


@login_required
def html_check_in(request, pk):
    appt = get_object_or_404(Appointment, pk=pk)
    appt.status = Appointment.Status.CHECKED_IN
    appt.save(update_fields=["status"])
    dj_messages.success(request, f"{appt.patient.full_name} checked in.")
    return redirect("appointments:list")


@login_required
def html_mark_no_show(request, pk):
    appt = get_object_or_404(Appointment, pk=pk)
    appt.status = Appointment.Status.NO_SHOW
    appt.save(update_fields=["status"])
    dj_messages.warning(request, "Marked as no-show.")
    return redirect("appointments:list")


@login_required
def html_start(request, pk):
    appt = get_object_or_404(Appointment, pk=pk)
    appt.status = Appointment.Status.IN_PROGRESS
    appt.save(update_fields=["status"])
    return redirect("clinical:encounter_create_from_appt", appointment_id=appt.id)


@login_required
def html_complete(request, pk):
    appt = get_object_or_404(Appointment, pk=pk)
    appt.status = Appointment.Status.COMPLETED
    appt.save(update_fields=["status"])
    dj_messages.success(request, "Appointment completed.")
    return redirect("appointments:list")