"""
Conservative language normalization for school-management Copilot questions.

Only high-confidence lexical variants are normalized. The helper does not
infer intent, add reporting periods, alter names, or broaden data scope.
"""
import re


# Common Ghana/UK school terminology and spelling variants. Keep mappings
# narrow: ambiguous words such as "class", "form", "pay" and "register" are
# deliberately not rewritten.
_WORD_ALIASES = {
    "pupils": "students",
    "pupil": "student",
    "learners": "students",
    "learner": "student",
    "enrolment": "enrollment",
    "enrol": "enroll",
    "enrolled": "enrolled",
    "programme": "program",
    "programmes": "programs",
    "behaviour": "behavior",
    "behaviours": "behaviors",
    "organisation": "organization",
    "organisations": "organizations",
    "organise": "organize",
    "organised": "organized",
    "analyse": "analyze",
    "analysed": "analyzed",
    "analysing": "analyzing",
    "recognise": "recognize",
    "recognised": "recognized",
    "recognising": "recognizing",
}

_PHRASE_ALIASES = (
    (r"\bschool\s+fees\b", "fees"),
    (r"\broll\s+call\b", "attendance"),
    (r"\bclass\s+register\b", "attendance"),
)


def normalize_school_query(question):
    """Normalize safe school-domain vocabulary while preserving user wording.

    The output is suitable for the existing deterministic query planner.
    Empty/non-string input is returned safely as an empty or string value.
    """
    text = re.sub(r"\s+", " ", str(question or "")).strip()
    if not text:
        return text

    for pattern, replacement in _PHRASE_ALIASES:
        text = re.sub(pattern, replacement, text, flags=re.IGNORECASE)

    def replace_word(match):
        word = match.group(0)
        replacement = _WORD_ALIASES.get(word.lower())
        if not replacement:
            return word
        if word.isupper():
            return replacement.upper()
        if word[:1].isupper():
            return replacement.capitalize()
        return replacement

    return re.sub(r"\b[A-Za-z]+\b", replace_word, text)
