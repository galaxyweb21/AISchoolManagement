import io
from datetime import timedelta

import qrcode
from django.core.files.base import ContentFile


def generate_qr_png(text: str) -> ContentFile:
    qr = qrcode.QRCode(version=None, box_size=8, border=2)
    qr.add_data(text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return ContentFile(buf.getvalue(), name=f"qr-{abs(hash(text))}.png")


def find_duplicate_patients(first_name, last_name, date_of_birth):
    """Return queryset of likely duplicates."""
    from .models import Patient
    return Patient.objects.filter(
        first_name__iexact=first_name.strip(),
        last_name__iexact=last_name.strip(),
        date_of_birth=date_of_birth,
    )