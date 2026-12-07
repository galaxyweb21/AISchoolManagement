from django import forms
from django.contrib.auth.forms import PasswordChangeForm
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from core.crud import TenantModelForm
from organization.models import Organization

from .models import User

PW_HINT = "Use 8+ characters with upper & lower case, a number and a symbol."


def _pw_attrs(strength=False, match=None, **extra):
    a = {"autocomplete": "new-password", "placeholder": " ", "class": "form-control", **extra}
    if strength:
        a["data-strength"] = "1"
    if match:
        a["data-match"] = match
    return a


# NEW FORM for staff self-service
class ProfileForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email", "phone", "avatar", "email_notifications"]
        widgets = {
            "avatar": forms.FileInput(attrs={"class": "form-control"}),
        }

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for name, field in self.fields.items():
            if name != "avatar":
                field.widget.attrs.update({"class": "form-control"})

        self.fields["email"].required = True


class UserForm(TenantModelForm):
    password1 = forms.CharField(label="Password", required=False, help_text=PW_HINT,
                                widget=forms.PasswordInput(attrs=_pw_attrs(strength=True)))
    password2 = forms.CharField(label="Confirm password", required=False,
                                widget=forms.PasswordInput(attrs=_pw_attrs(match="#id_password1")))

    class Meta:
        model = User
        # Added avatar here
        fields = ["username", "first_name", "last_name", "email", "phone", "role", "is_active", "email_notifications",
                  "avatar"]
        labels = {"is_active": "Account active (can sign in)"}

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        if self.instance.pk:
            self.fields["password1"].help_text = "Leave both blank to keep the current password. " + PW_HINT
        self.fields["email"].required = True
        me = getattr(self.request, "user", None)
        self.limited = bool(me) and not (me.is_superuser or me.role == "admin")
        if self.limited:
            self.fields["role"].choices = [c for c in self.fields["role"].choices if c[0] != "admin"]

    def clean_role(self):
        role = self.cleaned_data["role"]
        if self.limited and role == "admin":
            raise forms.ValidationError("Only an administrator can assign the Administrator role.")
        return role

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if not self.instance.pk and not p1:
            self.add_error("password1", "Set an initial password for this staff member.")
        elif p1 or p2:
            if p1 != p2:
                self.add_error("password2", "The two passwords do not match.")
            else:
                probe = User(username=data.get("username", ""), first_name=data.get("first_name", ""),
                             last_name=data.get("last_name", ""), email=data.get("email", ""))
                try:
                    validate_password(p1, probe)
                except ValidationError as exc:
                    self.add_error("password1", exc)
        return data

    def save(self, commit=True):
        u = super().save(commit=False)
        if self.cleaned_data.get("password1"):
            u.set_password(self.cleaned_data["password1"])
        if commit:
            u.save()
        return u


class RegisterForm(forms.Form):
    organization = forms.CharField(max_length=150, label="Hotel / company name")
    first_name = forms.CharField(max_length=60)
    last_name = forms.CharField(max_length=60)
    email = forms.EmailField()
    username = forms.CharField(max_length=150)
    password = forms.CharField(widget=forms.PasswordInput(attrs=_pw_attrs(strength=True)), help_text=PW_HINT)
    password2 = forms.CharField(label="Confirm password", widget=forms.PasswordInput(attrs=_pw_attrs(match="#id_password")))

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        for f in self.fields.values():
            f.widget.attrs.setdefault("class", "form-control")
            f.widget.attrs.setdefault("placeholder", " ")

    def clean_username(self):
        u = self.cleaned_data["username"]
        if User.objects.filter(username__iexact=u).exists():
            raise forms.ValidationError("That username is taken.")
        return u

    def clean(self):
        d = super().clean()
        if d.get("password") and d.get("password2") != d["password"]:
            self.add_error("password2", "The two passwords do not match.")
        elif d.get("password"):
            probe = User(username=d.get("username", ""), first_name=d.get("first_name", ""), last_name=d.get("last_name", ""), email=d.get("email", ""))
            try:
                validate_password(d["password"], probe)
            except ValidationError as exc:
                self.add_error("password", exc)
        return d

    def save(self):
        d = self.cleaned_data
        org = Organization.objects.create(name=d["organization"], email=d["email"])
        return User.objects.create_user(username=d["username"], password=d["password"], email=d["email"], first_name=d["first_name"],
                                        last_name=d["last_name"], organization=org, role="admin")


class StyledPasswordChangeForm(PasswordChangeForm):
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.fields["old_password"].widget.attrs.update({"class": "form-control", "placeholder": " "})
        self.fields["new_password1"].widget.attrs.update(_pw_attrs(strength=True))
        self.fields["new_password2"].widget.attrs.update(_pw_attrs(match="#id_new_password1"))
        self.fields["new_password1"].help_text = PW_HINT
