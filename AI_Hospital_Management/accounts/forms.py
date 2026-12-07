# accounts/forms.py
from django import forms
from django.contrib.auth import get_user_model
from .models import DoctorProfile, NurseProfile

User = get_user_model()


class StaffRegistrationForm(forms.ModelForm):
    password = forms.CharField(widget=forms.PasswordInput, required=True)
    password_confirm = forms.CharField(widget=forms.PasswordInput, required=True, label="Confirm Password")

    # Doctor-specific fields
    specialization = forms.CharField(max_length=120, required=False)
    license_number = forms.CharField(max_length=60, required=False)

    # Nurse-specific fields
    department = forms.CharField(max_length=120, required=False)

    class Meta:
        model = User
        fields = [
            'first_name', 'last_name', 'gender', 'date_of_birth', 'profile_picture',
            'email', 'phone', 'role', 'qualifications'
        ]
        widgets = {
            'date_of_birth': forms.DateInput(attrs={'type': 'date'}),
            'qualifications': forms.Textarea(attrs={'rows': 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Restrict roles to staff only (no patients)
        staff_roles = [
            (User.Role.ADMIN, "Admin"),
            (User.Role.DOCTOR, "Doctor"),
            (User.Role.NURSE, "Nurse"),
            (User.Role.RECEPTIONIST, "Receptionist"),
            (User.Role.PHARMACIST, "Pharmacist"),
            (User.Role.LAB_TECH, "Lab Technician"),
        ]
        self.fields['role'].choices = staff_roles

        # Add Bootstrap styling to all fields
        for field_name, field in self.fields.items():
            widget_name = field.widget.__class__.__name__
            css = "form-select" if widget_name in ("Select", "SelectMultiple") else "form-control"
            field.widget.attrs.setdefault("class", css)

    def clean(self):
        cleaned_data = super().clean()
        role = cleaned_data.get("role")
        password = cleaned_data.get("password")
        password_confirm = cleaned_data.get("password_confirm")

        # 1. Password matching
        if password and password_confirm and password != password_confirm:
            self.add_error('password_confirm', "Passwords do not match.")

        # 2. Role-specific validation
        if role == User.Role.DOCTOR:
            if not cleaned_data.get("specialization"):
                self.add_error('specialization', "Specialization is required for Doctors.")
            if not cleaned_data.get("license_number"):
                self.add_error('license_number', "License number is required for Doctors.")

        elif role == User.Role.NURSE:
            if not cleaned_data.get("department"):
                self.add_error('department', "Department is required for Nurses.")

        return cleaned_data


# accounts/forms.py (append this)
class StaffEditForm(StaffRegistrationForm):
    password = forms.CharField(widget=forms.PasswordInput, required=False, help_text="Leave blank to keep current password.")
    password_confirm = forms.CharField(widget=forms.PasswordInput, required=False, label="Confirm Password")

    def clean(self):
        cleaned_data = super().clean()
        password = cleaned_data.get("password")
        password_confirm = cleaned_data.get("password_confirm")

        # Only validate matching passwords if one of them was actually entered
        if password or password_confirm:
            if password != password_confirm:
                self.add_error('password_confirm', "Passwords do not match.")
        return cleaned_data