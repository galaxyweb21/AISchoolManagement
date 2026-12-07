from django import forms
from .models import Patient


class PatientForm(forms.ModelForm):
    class Meta:
        model = Patient
        fields = (
            "first_name", "last_name", "date_of_birth", "gender",
            "national_id", "phone", "email", "address",
            "blood_group", "allergies", "chronic_conditions",
        )
        widgets = {
            "date_of_birth": forms.DateInput(attrs={"type": "date"}),
            "address": forms.Textarea(attrs={"rows": 2}),
            "allergies": forms.Textarea(attrs={"rows": 2}),
            "chronic_conditions": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)