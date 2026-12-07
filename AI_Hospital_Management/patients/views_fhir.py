# patients/views_fhir.py
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from rest_framework import status
from .models import Patient
from core.fhir_utils import FHIRMapper
# Add to patients/views_fhir.py
from clinical.models import ClinicalEvaluation # Or your LabResult model if applicable

class FHIRPatientDetailView(APIView):
    """
    FHIR-compliant endpoint for retrieving a single Patient resource.
    Endpoint structure mirrors standard FHIR API spec: /api/fhir/R4/Patient/{id}
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, patient_id):
        try:
            patient = Patient.objects.get(pk=patient_id)
        except Patient.DoesNotExist:
            return Response(
                {
                    "resourceType": "OperationOutcome",
                    "issue": [{
                        "severity": "error",
                        "code": "not-found",
                        "diagnostics": f"Patient with ID {patient_id} not found."
                    }]
                },
                status=status.HTTP_404_NOT_FOUND
            )

        fhir_data = FHIRMapper.patient_to_fhir(patient)
        return Response(fhir_data, status=status.HTTP_200_OK)



class FHIRObservationDetailView(APIView):
    """
    FHIR-compliant endpoint for retrieving a single Observation resource (e.g., Lab Result/Vitals).
    Endpoint structure: /api/fhir/R4/Observation/{id}
    """
    permission_classes = [IsAuthenticated]

    def get(self, request, observation_id):
        # For demonstration, pulling from a mock/generic model lookup.
        # Replace 'ClinicalEvaluation' or custom model with your actual Lab/Vitals model.
        try:
            # Assuming you store metric data in a model or JSON snapshot
            record = ClinicalEvaluation.objects.get(pk=observation_id)
        except ClinicalEvaluation.DoesNotExist:
            return Response(
                {
                    "resourceType": "OperationOutcome",
                    "issue": [{
                        "severity": "error",
                        "code": "not-found",
                        "diagnostics": f"Observation with ID {observation_id} not found."
                    }]
                },
                status=status.HTTP_404_NOT_FOUND
            )

        # Map dummy or actual attributes
        class ObservationProxy:
            id = record.id
            patient_id = record.patient_id
            category = "laboratory"
            test_name = "Sample Panel Evaluation"
            loinc_code = "24323-8"
            recorded_at = record.created_at
            value = 1.2
            unit = "mg/dL"
            unit_code = "mg/dL"

        fhir_data = FHIRMapper.observation_to_fhir(ObservationProxy())
        return Response(fhir_data, status=status.HTTP_200_OK)