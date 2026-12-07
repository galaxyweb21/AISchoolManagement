from django.contrib import admin
from .models import Ward, Bed, Admission, BedTransfer, DischargeSummary


@admin.register(Ward)
class WardAdmin(admin.ModelAdmin):
    list_display = ("name", "ward_type", "floor", "bed_count", "available_bed_count", "is_active")
    list_filter = ("ward_type", "is_active")
    search_fields = ("name",)


@admin.register(Bed)
class BedAdmin(admin.ModelAdmin):
    list_display = ("ward", "bed_number", "bed_type", "status", "daily_rate")
    list_filter = ("ward", "bed_type", "status")
    search_fields = ("bed_number", "ward__name")


@admin.register(Admission)
class AdmissionAdmin(admin.ModelAdmin):
    list_display = ("patient", "bed", "admission_type", "status", "admitted_at", "discharged_at")
    list_filter = ("status", "admission_type")
    search_fields = ("patient__first_name", "patient__last_name", "patient__mrn")
    raw_id_fields = ("patient", "bed", "admitting_doctor", "encounter")


@admin.register(BedTransfer)
class BedTransferAdmin(admin.ModelAdmin):
    list_display = ("admission", "from_bed", "to_bed", "transferred_at", "transferred_by")


@admin.register(DischargeSummary)
class DischargeSummaryAdmin(admin.ModelAdmin):
    list_display = ("admission", "condition_on_discharge", "prepared_by", "ai_generated_draft")
