import random
import string


def generate_mrn(prefix="MRN"):
    """Generate a unique medical record number."""
    digits = "".join(random.choices(string.digits, k=8))
    return f"{prefix}-{digits}"