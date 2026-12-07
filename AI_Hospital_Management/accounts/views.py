from rest_framework import viewsets, permissions
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import *
from .serializers import (
    UserSerializer, DoctorProfileSerializer,
    NurseProfileSerializer, PatientProfileSerializer,
)
from .permissions import IsAdminOrReadOnly, IsSelfOrAdmin


# accounts/views.py
from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.contrib import messages
from django.db import transaction
from .forms import *
from django.shortcuts import render, redirect, get_object_or_404
from django.views.decorators.http import require_POST

from django.db.models import Q, Value
from django.db.models.functions import Concat
from django.contrib.auth import get_user_model

User = get_user_model()



class UserViewSet(viewsets.ModelViewSet):
    queryset = User.objects.all().order_by("username")
    serializer_class = UserSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrReadOnly]
    filterset_fields = ["role", "is_active"]
    search_fields = ["username", "email", "first_name", "last_name", "phone"]

    @action(detail=False, methods=["get"], url_path="me")
    def me(self, request):
        return Response(self.get_serializer(request.user).data)


class DoctorProfileViewSet(viewsets.ModelViewSet):
    queryset = DoctorProfile.objects.select_related("user").all()
    serializer_class = DoctorProfileSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrReadOnly]
    filterset_fields = ["specialization"]
    search_fields = ["user__first_name", "user__last_name", "specialization", "license_number"]


class NurseProfileViewSet(viewsets.ModelViewSet):
    queryset = NurseProfile.objects.select_related("user").all()
    serializer_class = NurseProfileSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrReadOnly]
    filterset_fields = ["department"]
    search_fields = ["user__first_name", "user__last_name", "department"]


class PatientProfileViewSet(viewsets.ModelViewSet):
    queryset = PatientProfile.objects.select_related("user").all()
    serializer_class = PatientProfileSerializer
    permission_classes = [permissions.IsAuthenticated, IsAdminOrReadOnly, IsSelfOrAdmin]
    search_fields = ["user__first_name", "user__last_name", "insurance_number"]


@login_required
def register_staff(request):
    if request.user.role != User.Role.ADMIN:
        raise PermissionDenied("Admin access only.")

    if request.method == 'POST':
        form = StaffRegistrationForm(request.POST, request.FILES)
        if form.is_valid():
            try:
                with transaction.atomic():
                    # 1. Save User (commit=False so we can hash the password)
                    user = form.save(commit=False)
                    user.username = form.cleaned_data['email'] # Use email as username
                    user.set_password(form.cleaned_data['password'])
                    user.save()

                    # 2. Create Role Profiles
                    if user.role == User.Role.DOCTOR:
                        DoctorProfile.objects.create(
                            user=user,
                            specialization=form.cleaned_data['specialization'],
                            license_number=form.cleaned_data['license_number']
                        )
                    elif user.role == User.Role.NURSE:
                        NurseProfile.objects.create(
                            user=user,
                            department=form.cleaned_data['department']
                        )

                    messages.success(request, f"Staff member {user.get_full_name()} created successfully.")
                    return redirect('accounts:staff_list')
            except Exception as e:
                messages.error(request, f"Error creating staff: {e}")
    else:
        form = StaffRegistrationForm()

    return render(request, 'accounts/register_staff.html', {'form': form})


@login_required
def staff_list(request):
    if request.user.role != User.Role.ADMIN:
        raise PermissionDenied("Admin access only.")

    staff = User.objects.exclude(role=User.Role.PATIENT).order_by('role', 'last_name')

    query = request.GET.get('q', '').strip()
    if query:
        staff = staff.annotate(
            full_name=Concat('first_name', Value(' '), 'last_name')
        ).filter(
            Q(full_name__icontains=query) |
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query) |
            Q(email__icontains=query) |
            Q(employee_id__icontains=query)
        )

    role_filter = request.GET.get('role', '').strip()
    if role_filter:
        staff = staff.filter(role=role_filter)

    context = {
        'staff': staff,
        'current_q': query,
        'current_role': role_filter,
    }

    return render(request, 'accounts/staff_list.html', context)


@login_required
def edit_staff(request, pk):
    if request.user.role != User.Role.ADMIN:
        raise PermissionDenied("Admin access only.")

    staff_member = get_object_or_404(User, pk=pk)

    # Pre-fill the role-specific fields for Doctor/Nurse
    initial_data = {}
    if staff_member.role == User.Role.DOCTOR and hasattr(staff_member, 'doctor_profile'):
        initial_data['specialization'] = staff_member.doctor_profile.specialization
        initial_data['license_number'] = staff_member.doctor_profile.license_number
    elif staff_member.role == User.Role.NURSE and hasattr(staff_member, 'nurse_profile'):
        initial_data['department'] = staff_member.nurse_profile.department

    if request.method == 'POST':
        form = StaffEditForm(request.POST, request.FILES, instance=staff_member, initial=initial_data)
        if form.is_valid():
            try:
                with transaction.atomic():
                    user = form.save(commit=False)

                    # Only update password if a new one was typed
                    new_password = form.cleaned_data.get('password')
                    if new_password:
                        user.set_password(new_password)

                    user.save()

                    # Update or create role profiles
                    if user.role == User.Role.DOCTOR:
                        DoctorProfile.objects.update_or_create(
                            user=user,
                            defaults={
                                'specialization': form.cleaned_data.get('specialization'),
                                'license_number': form.cleaned_data.get('license_number')
                            }
                        )
                    elif user.role == User.Role.NURSE:
                        NurseProfile.objects.update_or_create(
                            user=user,
                            defaults={'department': form.cleaned_data.get('department')}
                        )

                    messages.success(request, f"Staff member {user.get_full_name()} updated successfully.")
                    return redirect('accounts:staff_list')
            except Exception as e:
                messages.error(request, f"Error updating staff: {e}")
    else:
        form = StaffEditForm(instance=staff_member, initial=initial_data)

    return render(request, 'accounts/edit_staff.html', {'form': form, 'staff_member': staff_member})


@login_required
@require_POST
def toggle_staff_status(request, pk):
    if request.user.role != User.Role.ADMIN:
        raise PermissionDenied("Admin access only.")

    staff_member = get_object_or_404(User, pk=pk)

    # Prevent admin from deactivating themselves
    if staff_member == request.user:
        messages.error(request, "You cannot deactivate your own account.")
        return redirect('accounts:staff_list')

    # Toggle the status
    staff_member.is_active = not staff_member.is_active
    staff_member.save(update_fields=['is_active'])

    status_text = "activated" if staff_member.is_active else "deactivated"
    messages.success(request, f"Staff member {staff_member.get_full_name()} has been {status_text}.")

    return redirect('accounts:staff_list')