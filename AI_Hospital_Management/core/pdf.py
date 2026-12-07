import io
import os

from django.conf import settings
from django.template.loader import render_to_string
from xhtml2pdf import pisa


def link_callback(uri, rel):
    """
    Resolve STATIC_URL / MEDIA_URL paths to absolute system paths,
    so xhtml2pdf can find images and CSS on disk.
    """
    s_url = settings.STATIC_URL or "/static/"
    s_root = settings.STATIC_ROOT or settings.BASE_DIR / "staticfiles"
    m_url = settings.MEDIA_URL or "/media/"
    m_root = settings.MEDIA_ROOT or settings.BASE_DIR / "media"

    if uri.startswith(m_url):
        path = os.path.join(str(m_root), uri.replace(m_url, "", 1))
    elif uri.startswith(s_url):
        path = os.path.join(str(s_root), uri.replace(s_url, "", 1))
    elif uri.startswith("http://") or uri.startswith("https://"):
        return uri
    else:
        path = uri

    path = os.path.normpath(path)
    if not os.path.isfile(path):
        # Don't raise — just return the original URI so PDF rendering continues
        return uri
    return path


def render_pdf(template_name, context):
    """Render a Django template to PDF bytes using xhtml2pdf."""
    html = render_to_string(template_name, context)
    buffer = io.BytesIO()
    result = pisa.CreatePDF(
        io.BytesIO(html.encode("UTF-8")),
        dest=buffer,
        link_callback=link_callback,
        encoding="UTF-8",
    )
    if result.err:
        raise RuntimeError(f"xhtml2pdf failed to render {template_name}: {result.err}")
    return buffer.getvalue()


def pdf_response(pdf_bytes, filename):
    from django.http import HttpResponse
    response = HttpResponse(pdf_bytes, content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{filename}"'
    return response