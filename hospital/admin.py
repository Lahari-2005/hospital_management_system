from django.contrib import admin
from .models import Doctor, Patient, Appointment, MedicalReport


@admin.register(Doctor)
class DoctorAdmin(admin.ModelAdmin):
    list_display = (
        'name',
        'department',
        'specialization',
        'available_days',
        'experience',
        'consultation_fee',
        'is_active',
    )

    list_filter = (
        'department',
        'is_active',
    )

    search_fields = (
        'name',
        'specialization',
        'qualification',
    )

    list_editable = (
        'is_active',
    )

    list_per_page = 10


@admin.register(Patient)
class PatientAdmin(admin.ModelAdmin):
    list_display = (
    'patient_id',
    '__str__',
    'phone',
    'gender',
    'blood_group',
    'created_at'
)

    search_fields = (
        'user__username',
        'user__first_name',
        'user__last_name',
        'phone',
    )

    list_filter = (
        'gender',
        'blood_group',
    )

    readonly_fields = (
        'created_at',
    )

    list_per_page = 10


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = (
        'patient',
        'doctor',
        'appointment_date',
        'time_slot',
        'status',
        'created_at',
    )

    list_filter = (
        'status',
        'appointment_date',
        'doctor__department',
    )

    search_fields = (
        'patient__user__username',
        'doctor__name',
    )

    list_editable = (
        'status',
    )

    readonly_fields = (
        'created_at',
    )

    date_hierarchy = 'appointment_date'

    list_per_page = 10


@admin.register(MedicalReport)
class MedicalReportAdmin(admin.ModelAdmin):
    list_display = (
        'appointment',
        'created_at',
    )

    search_fields = (
        'appointment__patient__user__username',
        'diagnosis',
    )

    readonly_fields = (
        'created_at',
    )

    list_per_page = 10