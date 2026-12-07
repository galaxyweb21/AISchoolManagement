# ai_agent/tasks.py
from celery import shared_task
import logging
from patients.models import Patient
from django.contrib.auth.models import User
from .services import CDSSAgentService
from clinical.models import ClinicalEvaluation

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def process_async_cdss_evaluation(self, patient_id, user_id, symptoms, vitals, labs):
    """
    Background task to evaluate patient symptoms and vitals via AI
    without blocking the user's HTTP response cycle.
    """
    try:
        patient = Patient.objects.get(pk=patient_id)
        user = User.objects.get(pk=user_id) if user_id else None

        # Execute the heavy AI model service call
        ai_result = CDSSAgentService.evaluate_patient(vitals, symptoms, labs)

        # Save evaluation record
        evaluation = ClinicalEvaluation.objects.create(
            patient=patient,
            evaluated_by=user,
            symptoms=symptoms,
            vitals_snapshot=vitals,
            ai_response=ai_result
        )

        logger.info(f"Successfully processed async CDSS evaluation for patient {patient_id}")
        return {"status": "success", "evaluation_id": evaluation.id}

    except Exception as exc:
        logger.error(f"Error processing async CDSS evaluation: {str(exc)}")
        # Automatically retry on transient network or LLM API blips
        raise self.retry(exc=exc)