from .services import run_agent


def summarize_patient_history(patient, user=None):
    prompt = (
        "You are a clinical assistant. Summarize the following patient data for a doctor. "
        "Be concise. Do not invent facts.\n\n"
        f"Patient: {patient.full_name}, DOB {patient.date_of_birth}, "
        f"Gender {patient.gender}, Allergies: {patient.allergies or 'None recorded'}, "
        f"Chronic conditions: {patient.chronic_conditions or 'None recorded'}."
    )
    return run_agent(prompt, user=user, agent_name="summarize_patient_history", risk="LOW")


def check_drug_interaction(med_a, med_b, user=None):
    prompt = (
        f"List potential interactions between {med_a} and {med_b}. "
        "Reply with severity and a 2-sentence explanation."
    )
    return run_agent(prompt, user=user, agent_name="drug_interaction", risk="MEDIUM")


def suggest_diagnosis(symptoms: str, user=None):
    prompt = (
        "Given these symptoms, provide 3 differential diagnoses with ICD-10 codes. "
        "Format as a numbered list. This is decision support only, not a final diagnosis.\n\n"
        f"Symptoms: {symptoms}"
    )
    return run_agent(
        prompt, user=user, agent_name="suggest_diagnosis",
        risk="HIGH", requires_approval=True,
    )


def explain_lab_result(lab_result, user=None):
    """Plain-language explanation of a lab result for clinicians (and, once
    reviewed, patients). Decision support only - never overwrites the raw
    value, and is always attributed as AI-generated wherever it's shown."""
    test = lab_result.order.test
    prompt = (
        "You are a clinical assistant explaining a lab result to a doctor in plain language. "
        "Be concise (3-4 sentences). State whether the value is in range, and what it "
        "typically indicates clinically. Do not suggest a treatment plan.\n\n"
        f"Test: {test.name} ({test.code})\n"
        f"Result: {lab_result.result_value} {test.unit}\n"
        f"Reference range: {lab_result.reference_range or f'{test.normal_min}-{test.normal_max} {test.unit}'}\n"
        f"Flagged abnormal: {lab_result.is_abnormal}"
    )
    return run_agent(prompt, user=user, agent_name="explain_lab_result", risk="LOW")


def triage_assist(symptoms: str, vitals: dict, user=None):
    """Suggests an ESI-style acuity level (1-5) for a walk-in/ER patient based
    on presenting symptoms and vitals. HIGH risk + requires_approval: a nurse
    or doctor must confirm the level before it drives any queue priority."""
    vitals_str = ", ".join(f"{k}: {v}" for k, v in (vitals or {}).items()) or "not recorded"
    prompt = (
        "You are a triage assistant using the Emergency Severity Index (ESI). "
        "Given the symptoms and vitals below, suggest an ESI level from 1 (resuscitation, "
        "most urgent) to 5 (non-urgent), and a one-sentence justification. "
        "This is decision support only - a qualified nurse must confirm it.\n\n"
        f"Symptoms: {symptoms}\n"
        f"Vitals: {vitals_str}"
    )
    return run_agent(
        prompt, user=user, agent_name="triage_assist",
        risk="HIGH", requires_approval=True,
    )