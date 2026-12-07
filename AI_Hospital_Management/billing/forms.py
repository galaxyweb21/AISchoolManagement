from django import forms
from .models import Invoice, InvoiceItem, Payment, InsuranceClaim


class InvoiceForm(forms.ModelForm):
    class Meta:
        model = Invoice
        fields = ("patient", "encounter", "total_amount", "amount_paid", "status")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)


class InvoiceItemForm(forms.ModelForm):
    class Meta:
        model = InvoiceItem
        fields = ("invoice", "service_code", "description", "quantity", "unit_price")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)


class PaymentForm(forms.ModelForm):
    class Meta:
        model = Payment
        fields = ("invoice", "amount", "method", "reference")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)


class InsuranceClaimForm(forms.ModelForm):
    class Meta:
        model = InsuranceClaim
        fields = ("invoice", "provider", "policy_number", "claim_amount", "status", "response_date")
        widgets = {"response_date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)