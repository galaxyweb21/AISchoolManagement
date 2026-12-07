from django import forms
from .models import Encounter, Diagnosis, Prescription, VitalSign
from pharmacy.models import Medicine


class EncounterForm(forms.ModelForm):
    class Meta:
        model = Encounter
        fields = ("patient", "doctor", "encounter_type", "chief_complaint", "notes")
        widgets = {
            "chief_complaint": forms.Textarea(attrs={"rows": 2}),
            "notes": forms.Textarea(attrs={"rows": 4}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)


class DiagnosisForm(forms.ModelForm):
    class Meta:
        model = Diagnosis
        fields = ("icd10_code", "description", "is_primary")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")


class PrescriptionForm(forms.ModelForm):
    class Meta:
        model = Prescription
        fields = ("medicine_name", "dosage", "frequency", "duration_days", "instructions")
        widgets = {"instructions": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Build choices from the pharmacy database
        medicines = Medicine.objects.all().prefetch_related("batches")
        choices = [("", "---------")]
        for med in medicines:
            # Calculate live stock across all batches
            live_stock = sum(batch.quantity for batch in med.batches.all())

            # Show red/out of stock warning in the dropdown
            stock_text = f"In Stock ({live_stock})" if live_stock > 0 else "OUT OF STOCK"
            choices.append((med.name, f"{med.name} - [{stock_text}]"))

        self.fields['medicine_name'] = forms.ChoiceField(
            choices=choices,
            widget=forms.Select(attrs={"class": "form-select"}),
            required=True
        )

        for field in self.fields.values():
            if field.name != 'medicine_name':
                field.widget.attrs.setdefault("class", "form-control")


class VitalSignForm(forms.ModelForm):
    class Meta:
        model = VitalSign
        fields = (
            "temperature_c", "heart_rate", "blood_pressure",
            "respiratory_rate", "oxygen_saturation",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            field.widget.attrs.setdefault("class", "form-control")