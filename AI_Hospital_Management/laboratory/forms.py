from django import forms
from .models import LabTest, LabOrder, LabResult


class LabTestForm(forms.ModelForm):
    class Meta:
        model = LabTest
        fields = ("name", "code", "price", "sample_type")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class LabOrderForm(forms.ModelForm):
    class Meta:
        model = LabOrder
        fields = ("encounter", "test", "ordered_by", "status")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)


class LabResultForm(forms.ModelForm):
    class Meta:
        model = LabResult
        fields = ("order", "result_value", "reference_range", "is_abnormal", "document")
        widgets = {"result_value": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)