from datetime import date, timedelta

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone

from accounts.models import DoctorProfile
from patients.models import Patient
from .models import Appointment

User = get_user_model()


class AppointmentConflictTests(TestCase):
    def setUp(self):
        doc_user = User.objects.create_user(
            username="dr_house", password="pass1234", role=User.Role.DOCTOR
        )
        self.doctor = DoctorProfile.objects.create(
            user=doc_user, specialization="Diagnostics", license_number="LIC-001",
        )
        self.patient_a = Patient.objects.create(
            first_name="Alice", last_name="Anders",
            date_of_birth=date(1990, 1, 1), gender=Patient.Gender.FEMALE,
        )
        self.patient_b = Patient.objects.create(
            first_name="Bob", last_name="Baker",
            date_of_birth=date(1985, 5, 5), gender=Patient.Gender.MALE,
        )
        self.base_time = timezone.now().replace(minute=0, second=0, microsecond=0) + timedelta(days=1)

    def test_no_conflict_for_first_booking(self):
        appt = Appointment(
            patient=self.patient_a, doctor=self.doctor,
            scheduled_at=self.base_time, duration_minutes=30,
        )
        self.assertIsNone(appt.has_conflict())

    def test_overlapping_slot_is_a_conflict(self):
        Appointment.objects.create(
            patient=self.patient_a, doctor=self.doctor,
            scheduled_at=self.base_time, duration_minutes=30,
        )
        overlapping = Appointment(
            patient=self.patient_b, doctor=self.doctor,
            scheduled_at=self.base_time + timedelta(minutes=15), duration_minutes=30,
        )
        self.assertIsNotNone(overlapping.has_conflict())

    def test_back_to_back_slots_do_not_conflict(self):
        Appointment.objects.create(
            patient=self.patient_a, doctor=self.doctor,
            scheduled_at=self.base_time, duration_minutes=30,
        )
        back_to_back = Appointment(
            patient=self.patient_b, doctor=self.doctor,
            scheduled_at=self.base_time + timedelta(minutes=30), duration_minutes=30,
        )
        self.assertIsNone(back_to_back.has_conflict())

    def test_cancelled_appointment_does_not_block_slot(self):
        existing = Appointment.objects.create(
            patient=self.patient_a, doctor=self.doctor,
            scheduled_at=self.base_time, duration_minutes=30,
            status=Appointment.Status.CANCELLED,
        )
        new_appt = Appointment(
            patient=self.patient_b, doctor=self.doctor,
            scheduled_at=self.base_time, duration_minutes=30,
        )
        self.assertIsNone(new_appt.has_conflict())
        self.assertEqual(existing.status, Appointment.Status.CANCELLED)

    def test_unique_doctor_slot_constraint_blocks_exact_duplicate(self):
        Appointment.objects.create(
            patient=self.patient_a, doctor=self.doctor,
            scheduled_at=self.base_time, duration_minutes=30,
        )
        from django.db import IntegrityError, transaction
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Appointment.objects.create(
                    patient=self.patient_b, doctor=self.doctor,
                    scheduled_at=self.base_time, duration_minutes=30,
                )
