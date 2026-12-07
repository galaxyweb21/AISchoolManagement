from datetime import date, timedelta

from django.test import TestCase

from accounts.models import DoctorProfile
from clinical.models import Encounter, Prescription
from patients.models import Patient
from django.contrib.auth import get_user_model
from .models import Medicine, MedicineBatch, Dispense, StockLog

User = get_user_model()


class DispenseStockTests(TestCase):
    """Dispensing must atomically decrement batch stock and leave an audit
    trail in StockLog - this is the one place a bug silently costs real money
    or, worse, tells a pharmacist there's stock when there isn't."""

    def setUp(self):
        doc_user = User.objects.create_user(username="dr_strange", password="x", role=User.Role.DOCTOR)
        self.doctor = DoctorProfile.objects.create(
            user=doc_user, specialization="General", license_number="LIC-77",
        )
        self.patient = Patient.objects.create(
            first_name="Eve", last_name="Evans",
            date_of_birth=date(1988, 2, 2), gender=Patient.Gender.FEMALE,
        )
        self.encounter = Encounter.objects.create(patient=self.patient, doctor=self.doctor)
        self.prescription = Prescription.objects.create(
            encounter=self.encounter, medicine_name="Amoxicillin",
            dosage="500mg", frequency="TID", duration_days=7,
        )
        self.medicine = Medicine.objects.create(name="Amoxicillin", unit_price=2)
        self.batch = MedicineBatch.objects.create(
            medicine=self.medicine, batch_number="B-001",
            expiry_date=date.today() + timedelta(days=365), quantity=100,
        )

    def test_dispense_reduces_batch_quantity(self):
        Dispense.objects.create(prescription=self.prescription, batch=self.batch, quantity=30)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.quantity, 70)

    def test_dispense_never_takes_batch_below_zero(self):
        Dispense.objects.create(prescription=self.prescription, batch=self.batch, quantity=1000)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.quantity, 0)

    def test_dispense_creates_a_stock_log_entry(self):
        Dispense.objects.create(prescription=self.prescription, batch=self.batch, quantity=10)
        log = StockLog.objects.get(batch=self.batch)
        self.assertEqual(log.change, -10)
        self.assertEqual(log.reason, StockLog.Reason.DISPENSED)

    def test_two_dispenses_accumulate_correctly(self):
        Dispense.objects.create(prescription=self.prescription, batch=self.batch, quantity=10)
        Dispense.objects.create(prescription=self.prescription, batch=self.batch, quantity=15)
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.quantity, 75)
        self.assertEqual(StockLog.objects.filter(batch=self.batch).count(), 2)
