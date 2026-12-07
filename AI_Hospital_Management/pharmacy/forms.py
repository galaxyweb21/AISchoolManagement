from django import forms
from .models import Medicine, MedicineBatch, Dispense, StockLog


class MedicineForm(forms.ModelForm):
    class Meta:
        model = Medicine
        fields = ("name", "generic_name", "category", "unit", "unit_price", "reorder_level")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)


class MedicineBatchForm(forms.ModelForm):
    class Meta:
        model = MedicineBatch
        fields = ("medicine", "batch_number", "expiry_date", "quantity")
        widgets = {"expiry_date": forms.DateInput(attrs={"type": "date"})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)


class DispenseForm(forms.ModelForm):
    class Meta:
        model = Dispense
        fields = ("prescription", "batch", "quantity")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)


class StockLogForm(forms.ModelForm):
    class Meta:
        model = StockLog
        fields = ("batch", "change", "reason", "note")
        widgets = {"note": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)