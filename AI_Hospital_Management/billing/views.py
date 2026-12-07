from django.contrib.auth.decorators import login_required
from django.shortcuts import render, get_object_or_404
from rest_framework import viewsets, permissions

from .models import Invoice, InvoiceItem, Payment, InsuranceClaim
from .serializers import (
    InvoiceSerializer, InvoiceItemSerializer,
    PaymentSerializer, InsuranceClaimSerializer,
)
from core.pdf import render_pdf, pdf_response


# =========================
# DRF API ViewSets
# =========================

class InvoiceViewSet(viewsets.ModelViewSet):
    queryset = Invoice.objects.prefetch_related("items", "payments").all()
    serializer_class = InvoiceSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status", "patient"]
    search_fields = ["patient__first_name", "patient__last_name"]

    def get_queryset(self):
        qs = super().get_queryset()
        if self.request.user.role == "PATIENT":
            return qs.filter(patient__user=self.request.user)
        return qs


class InvoiceItemViewSet(viewsets.ModelViewSet):
    queryset = InvoiceItem.objects.all()
    serializer_class = InvoiceItemSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["invoice"]


class PaymentViewSet(viewsets.ModelViewSet):
    queryset = Payment.objects.all()
    serializer_class = PaymentSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["invoice", "method"]


class InsuranceClaimViewSet(viewsets.ModelViewSet):
    queryset = InsuranceClaim.objects.all()
    serializer_class = InsuranceClaimSerializer
    permission_classes = [permissions.IsAuthenticated]
    filterset_fields = ["status", "provider"]


# =========================
# HTML Views
# =========================

@login_required
def invoice_list(request):
    qs = Invoice.objects.select_related("patient").order_by("-created_at")
    if request.user.role == "PATIENT":
        qs = qs.filter(patient__user=request.user)
    return render(request, "billing/invoice_list.html", {"invoices": qs})


@login_required
def invoice_detail(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    return render(request, "billing/invoice_detail.html", {"invoice": invoice})


@login_required
def invoice_pdf(request, pk):
    invoice = get_object_or_404(Invoice, pk=pk)
    pdf = render_pdf("pdf/invoice.html", {"invoice": invoice})
    filename = f"invoice-{invoice.id}.pdf"
    return pdf_response(pdf, filename)