from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase

from patients.models import Patient
from .models import Ward, Bed, Admission


class BedOccupancyTests(TestCase):
    """The whole point of the inpatient app is that a bed can never be
    double-booked and always reflects reality after admit/discharge/transfer."""

    def setUp(self):
        self.ward = Ward.objects.create(name="General Ward A", ward_type=Ward.WardType.GENERAL)
        self.bed = Bed.objects.create(ward=self.ward, bed_number="A1")
        self.patient = Patient.objects.create(
            first_name="Carla", last_name="Cross",
            date_of_birth=date(1978, 3, 12), gender=Patient.Gender.FEMALE,
        )
        self.other_patient = Patient.objects.create(
            first_name="Dan", last_name="Diaz",
            date_of_birth=date(1992, 7, 20), gender=Patient.Gender.MALE,
        )

    def test_bed_starts_available(self):
        self.assertEqual(self.bed.status, Bed.Status.AVAILABLE)

    def test_admission_occupies_the_bed(self):
        Admission.objects.create(patient=self.patient, bed=self.bed)
        self.bed.refresh_from_db()
        self.assertEqual(self.bed.status, Bed.Status.OCCUPIED)

    def test_cannot_double_book_an_occupied_bed(self):
        Admission.objects.create(patient=self.patient, bed=self.bed)
        with self.assertRaises(ValidationError):
            Admission.objects.create(patient=self.other_patient, bed=self.bed)

    def test_discharge_frees_the_bed_for_cleaning(self):
        admission = Admission.objects.create(patient=self.patient, bed=self.bed)
        admission.discharge()
        self.bed.refresh_from_db()
        admission.refresh_from_db()
        self.assertEqual(self.bed.status, Bed.Status.CLEANING)
        self.assertEqual(admission.status, Admission.Status.DISCHARGED)
        self.assertIsNotNone(admission.discharged_at)

    def test_bed_freed_after_discharge_can_be_reused(self):
        first = Admission.objects.create(patient=self.patient, bed=self.bed)
        first.discharge()
        self.bed.status = Bed.Status.AVAILABLE
        self.bed.save(update_fields=["status"])
        second = Admission.objects.create(patient=self.other_patient, bed=self.bed)
        self.assertEqual(second.status, Admission.Status.ADMITTED)

    def test_ward_occupancy_rate(self):
        Bed.objects.create(ward=self.ward, bed_number="A2")
        Admission.objects.create(patient=self.patient, bed=self.bed)
        self.assertEqual(self.ward.occupancy_rate, 50.0)
