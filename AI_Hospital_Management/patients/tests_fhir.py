# patients/tests_fhir.py
from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient
from rest_framework import status
from django.contrib.auth.models import User
from .models import Patient


class FHIRInteropTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.user = User.objects.create_user(username='interop_test_user', password='securepassword123')
        self.client.force_authenticate(user=self.user)

        # Create a sample patient
        self.patient = Patient.objects.create(
            first_name="Jane",
            last_name="Doe",
            gender="Female",
            date_of_birth="1990-05-12",
            phone_number="555-0199"
        )
        self.url = reverse('patients:fhir-patient-detail', kwargs={'patient_id': self.patient.id})

    def test_get_fhir_patient_success(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["resourceType"], "Patient")
        self.assertEqual(response.data["name"][0]["family"], "Doe")
        self.assertEqual(response.data["gender"], "female")