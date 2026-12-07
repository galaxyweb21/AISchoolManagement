from django.contrib import admin
from .models import Patient, EmergencyContact


class EmergencyContactInline(admin.TabularInline):
    model = EmergencyContact
    extra = 0


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = ("mrn", "full_name", "gender", "date_of_birth", "phone", "is_active")
    list_filter = ("gender", "is_active", "blood_group")
    search_fields = ("mrn", "first_name", "last_name", "national_id", "phone", "email")
    readonly_fields = ("mrn",)
    inlines = [EmergencyContactInline]


@admin.register(EmergencyContact)
class EmergencyContactAdmin(admin.ModelAdmin):
    list_display = ("patient", "name", "relationship", "phone")
    search_fields = ("patient__first_name", "patient__last_name", "name")

