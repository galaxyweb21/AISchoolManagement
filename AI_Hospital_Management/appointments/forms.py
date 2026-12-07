from django import forms
from .models import Appointment, Availability, Triage


class AppointmentForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = (
            "patient", "doctor", "scheduled_at", "duration_minutes",
            "reason", "notes",
        )
        widgets = {
            "scheduled_at": forms.DateTimeInput(attrs={"type": "datetime-local"}),
            "reason": forms.Textarea(attrs={"rows": 2}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def clean(self):
        cleaned = super().clean()
        doctor = cleaned.get("doctor")
        scheduled = cleaned.get("scheduled_at")
        duration = cleaned.get("duration_minutes") or 30

        if doctor and scheduled:
            from datetime import timedelta
            end = scheduled + timedelta(minutes=duration)
            conflicts = Appointment.objects.filter(
                doctor=doctor,
                scheduled_at__lt=end,
                status__in=["SCHEDULED", "CHECKED_IN", "IN_PROGRESS"],
            ).exclude(
                scheduled_at__lt=scheduled - timedelta(minutes=120)   # ignore distant past
            )
            for other in conflicts:
                other_end = other.scheduled_at + timedelta(minutes=other.duration_minutes)
                if other.scheduled_at < end and other_end > scheduled:
                    raise forms.ValidationError(
                        f"Doctor is already booked {other.scheduled_at:%H:%M}–{other_end:%H:%M}."
                    )
        return cleaned

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)


class AvailabilityForm(forms.ModelForm):
    class Meta:
        model = Availability
        fields = ("doctor", "weekday", "start_time", "end_time", "slot_minutes")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)


class TriageForm(forms.ModelForm):
    class Meta:
        model = Triage
        fields = ("appointment", "acuity", "symptoms", "vitals")
        widgets = {"symptoms": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)