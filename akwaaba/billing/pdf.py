from io import BytesIO

from django.template.loader import render_to_string
from xhtml2pdf import pisa


def invoice_pdf_bytes(inv):
    html = render_to_string("billing/invoice_pdf.html", {"inv": inv, "org": inv.organization, "payments": inv.payments.filter(status="success")})
    buf = BytesIO()
    pisa.CreatePDF(html, dest=buf)
    return buf.getvalue()
