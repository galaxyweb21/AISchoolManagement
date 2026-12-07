# clinical/services.py
from ai_agent.services import CDSSAgentService
from .models import ClinicalEvaluation

class ClinicalWorkflowService:
    """
    Handles clinical business logic, combining patient data retrieval
    with AI evaluation triggers.
    """

    @staticmethod
    def run_and_save_cdss_evaluation(patient, user, symptoms: str, vitals: dict, labs: list):
        # 1. Fetch AI evaluation results from the ai_agent service
        ai_result = CDSSAgentService.evaluate_patient(vitals, symptoms, labs)

        # 2. Persist the evaluation for medical compliance and history tracking
        evaluation = ClinicalEvaluation.objects.create(
            patient=patient,
            evaluated_by=user,
            symptoms=symptoms,
            vitals_snapshot=vitals,
            ai_response=ai_result
        )

        return evaluation