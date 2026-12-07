# accounts/models.py
import random
import string
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.db.models.signals import pre_save
from django.dispatch import receiver
from core.models import TimeStampedModel


class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "ADMIN", "Admin"
        DOCTOR = "DOCTOR", "Doctor"
        NURSE = "NURSE", "Nurse"
        RECEPTIONIST = "RECEPTIONIST", "Receptionist"
        PHARMACIST = "PHARMACIST", "Pharmacist"
        LAB_TECH = "LAB_TECH", "Lab Technician"
        PATIENT = "PATIENT", "Patient"

    class Gender(models.TextChoices):
        MALE = "M", "Male"
        FEMALE = "F", "Female"
        OTHER = "O", "Other"

    role = models.CharField(max_length=20, choices=Role.choices, default=Role.PATIENT)
    phone = models.CharField(max_length=20, blank=True)
    employee_id = models.CharField(max_length=30, blank=True, null=True, unique=True)

    gender = models.CharField(max_length=1, choices=Gender.choices, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    profile_picture = models.ImageField(upload_to='staff_profiles/', null=True, blank=True)
    qualifications = models.TextField(blank=True, help_text="e.g. BSc Nursing, MBChB, etc.")

    def __str__(self):
        return f"{self.get_full_name() or self.username} ({self.role})"


# ==========================================
# SIGNALS MUST BE OUTSIDE THE CLASS
# ==========================================

def generate_employee_id(role):
    """Generates a unique Employee ID based on role, e.g., EMP-DOC-8472"""
    prefix = {
        'DOCTOR': 'DOC',
        'NURSE': 'NUR',
        'ADMIN': 'ADM',
        'PHARMACIST': 'PHA',
        'LAB_TECH': 'LAB',
        'RECEPTIONIST': 'REC'
    }.get(role, 'STF')

    digits = ''.join(random.choices(string.digits, k=4))
    return f"EMP-{prefix}-{digits}"


@receiver(pre_save, sender=User)
def set_employee_id(sender, instance, **kwargs):
    # Only generate if the user is staff (not a patient) and doesn't have an ID yet
    if instance.role != User.Role.PATIENT and not instance.employee_id:
        new_id = generate_employee_id(instance.role)
        while User.objects.filter(employee_id=new_id).exists():
            new_id = generate_employee_id(instance.role)
        instance.employee_id = new_id


class DoctorProfile(TimeStampedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="doctor_profile")
    specialization = models.CharField(max_length=120)
    license_number = models.CharField(max_length=60, unique=True)
    years_of_experience = models.PositiveIntegerField(default=0)
    consultation_fee = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    bio = models.TextField(blank=True)

    def __str__(self):
        return f"Dr. {self.user.get_full_name()} — {self.specialization}"


class NurseProfile(TimeStampedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="nurse_profile")
    department = models.CharField(max_length=120)
    license_number = models.CharField(max_length=60, blank=True)


class PatientProfile(TimeStampedModel):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="patient_profile")
    blood_group = models.CharField(max_length=5, blank=True)
    allergies = models.TextField(blank=True)
    emergency_contact_name = models.CharField(max_length=120, blank=True)
    emergency_contact_phone = models.CharField(max_length=20, blank=True)
    insurance_provider = models.CharField(max_length=120, blank=True)
    insurance_number = models.CharField(max_length=60, blank=True)