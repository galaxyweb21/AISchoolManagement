import os
import joblib
from django.conf import settings

# Load the model once at startup (assuming you copy triage_model.pkl into your HMS project root)
_MODEL = None


def _load_model():
    global _MODEL
    if _MODEL is None:
        path = os.path.join(settings.BASE_DIR, 'triage_model.pkl')
        if os.path.exists(path):
            _MODEL = joblib.load(path)
    return _MODEL


def predict_acuity(symptom_dict):
    """
    Takes a dict like {"fever": True, "cough": True}
    Returns an ESI Acuity Level (1-5) mapped from our Scikit-learn model.
    """
    model = _load_model()
    if not model:
        return 3  # Default to Urgent if model is missing

    SYMPTOM_ORDER = ['fever', 'cough', 'headache', 'fatigue',
                     'sore_throat', 'shortness_of_breath', 'vomiting', 'diarrhea']

    codes = [1 if symptom_dict.get(s) else 0 for s in SYMPTOM_ORDER]

    # Our sklearn model outputs 0, 1, 2.
    # We map them to ESI (1=Resuscitation, 2=Emergent, 3=Urgent, 4=Less Urgent, 5=Non-Urgent)
    prediction = int(model.predict([codes])[0])

    if prediction == 2: return 2  # High -> Emergent
    if prediction == 1: return 3  # Moderate -> Urgent
    return 4  # Low -> Less Urgent