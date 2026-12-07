# core/fhir_utils.py

class FHIRMapper:
    """
    Utility to map internal hospital models to standard HL7 FHIR resource schemas.
    """

    @staticmethod
    def patient_to_fhir(patient) -> dict:
        """
        Transforms an internal Patient model instance into a standard FHIR Patient resource.
        """
        # Assuming typical fields like first_name, last_name, dob, gender, phone exist on the patient model
        fhir_resource = {
            "resourceType": "Patient",
            "id": str(patient.id),
            "identifier": [
                {
                    "system": "https://hospital.smart-system.local/mrn",
                    "value": getattr(patient, 'mrn', f"MRN-{patient.id}")
                }
            ],
            "active": True,
            "name": [
                {
                    "use": "official",
                    "family": getattr(patient, 'last_name', ''),
                    "given": [getattr(patient, 'first_name', '')]
                }
            ],
            "gender": getattr(patient, 'gender', 'unknown').lower(),
            "birthDate": str(getattr(patient, 'date_of_birth', '')),
            "telecom": [
                {
                    "system": "phone",
                    "value": getattr(patient, 'phone_number', ''),
                    "use": "mobile"
                }
            ]
        }
        return fhir_resource

    @staticmethod
    def observation_to_fhir(observation_record) -> dict:
        """
        Transforms an internal lab or vital record into a standard FHIR Observation resource.
        """
        fhir_observation = {
            "resourceType": "Observation",
            "id": str(observation_record.id),
            "status": "final",
            "category": [
                {
                    "coding": [
                        {
                            "system": "http://terminology.hl7.org/CodeSystem/observation-category",
                            "code": getattr(observation_record, 'category', 'laboratory'),
                            "display": getattr(observation_record, 'category_display', 'Laboratory')
                        }
                    ]
                }
            ],
            "code": {
                "coding": [
                    {
                        "system": "http://loinc.org",
                        "code": getattr(observation_record, 'loinc_code', '883-9'),
                        "display": getattr(observation_record, 'test_name', 'Blood Test')
                    }
                ],
                "text": getattr(observation_record, 'test_name', 'Lab Result')
            },
            "subject": {
                "reference": f"Patient/{observation_record.patient_id}"
            },
            "effectiveDateTime": str(getattr(observation_record, 'recorded_at', '')),
            "valueQuantity": {
                "value": float(getattr(observation_record, 'value', 0.0)),
                "unit": getattr(observation_record, 'unit', ''),
                "system": "http://unitsofmeasure.org",
                "code": getattr(observation_record, 'unit_code', '')
            }
        }
        return fhir_observation