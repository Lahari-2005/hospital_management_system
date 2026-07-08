from django.db import models
from django.contrib.auth.models import User
from django.core.validators import MinValueValidator


# ─────────────────────────────────────────────────────────────
# Doctor
# ─────────────────────────────────────────────────────────────

class Doctor(models.Model):

    class Department(models.TextChoices):
        CARDIOLOGY = 'Cardiology', 'Cardiology'
        PEDIATRICS = 'Pediatrics', 'Pediatrics'
        ORTHOPEDICS = 'Orthopedics', 'Orthopedics'
        NEUROLOGY = 'Neurology', 'Neurology'

    class DayOfWeek(models.TextChoices):
        MONDAY = 'Monday', 'Monday'
        TUESDAY = 'Tuesday', 'Tuesday'
        WEDNESDAY = 'Wednesday', 'Wednesday'
        THURSDAY = 'Thursday', 'Thursday'
        FRIDAY = 'Friday', 'Friday'
        SATURDAY = 'Saturday', 'Saturday'
        SUNDAY = 'Sunday', 'Sunday'

    name = models.CharField(max_length=150)

    department = models.CharField(
        max_length=50,
        choices=Department.choices,
    )

    specialization = models.CharField(max_length=200)

    qualification = models.CharField(
        max_length=200,
        help_text="Example: MBBS, MD, MS"
    )

    experience = models.PositiveIntegerField(
        validators=[MinValueValidator(0)]
    )

    consultation_fee = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        validators=[MinValueValidator(0)]
    )

    available_days = models.CharField(
        max_length=100,
        help_text="Example: Monday,Wednesday,Friday"
    )

    profile_photo = models.ImageField(
        upload_to="doctors/photos/",
        blank=True,
        null=True
    )

    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ['department', 'name']

    def __str__(self):
        return f"Dr. {self.name}"

    def get_available_days_list(self):
        return [
            day.strip()
            for day in self.available_days.split(",")
            if day.strip()
        ]


# ─────────────────────────────────────────────────────────────
# Patient
# ─────────────────────────────────────────────────────────────

class Patient(models.Model):

    class BloodGroup(models.TextChoices):
        A_POS = "A+", "A+"
        A_NEG = "A-", "A-"
        B_POS = "B+", "B+"
        B_NEG = "B-", "B-"
        AB_POS = "AB+", "AB+"
        AB_NEG = "AB-", "AB-"
        O_POS = "O+", "O+"
        O_NEG = "O-", "O-"

    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name="patient_profile"
    )

    patient_id = models.CharField(
        max_length=9,
        unique=True,
        editable=False
    )

    date_of_birth = models.DateField(
        blank=True,
        null=True
    )

    age = models.PositiveIntegerField(
        blank=True,
        null=True
    )

    gender = models.CharField(
        max_length=10,
        choices=[
            ("Male", "Male"),
            ("Female", "Female"),
            ("Other", "Other")
        ],
        blank=True
    )

    blood_group = models.CharField(
        max_length=5,
        choices=BloodGroup.choices,
        blank=True
    )

    phone = models.CharField(
        max_length=15,
        blank=True
    )

    address = models.TextField(
        blank=True
    )

    profile_photo = models.ImageField(
        upload_to="patients/photos/",
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ['user__last_name', 'user__first_name']

    def save(self, *args, **kwargs):

        if not self.patient_id:

            last_patient = Patient.objects.order_by("id").last()

            if last_patient:
                last_number = int(last_patient.patient_id.replace("CNH", ""))
                self.patient_id = f"CNH{last_number + 1:06d}"
            else:
                self.patient_id = "CNH000001"

        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.patient_id} - {self.user.get_full_name() or self.user.username}"


# ─────────────────────────────────────────────────────────────
# Appointment
# ─────────────────────────────────────────────────────────────

class Appointment(models.Model):

    class Status(models.TextChoices):
        PENDING = "Pending", "Pending"
        CONFIRMED = "Confirmed", "Confirmed"
        COMPLETED = "Completed", "Completed"
        CANCELLED = "Cancelled", "Cancelled"

    class TimeSlot(models.TextChoices):
        SLOT_0900 = "09:00", "09:00 AM"
        SLOT_0930 = "09:30", "09:30 AM"
        SLOT_1000 = "10:00", "10:00 AM"
        SLOT_1030 = "10:30", "10:30 AM"
        SLOT_1100 = "11:00", "11:00 AM"
        SLOT_1130 = "11:30", "11:30 AM"
        SLOT_1200 = "12:00", "12:00 PM"
        SLOT_1400 = "14:00", "02:00 PM"
        SLOT_1430 = "14:30", "02:30 PM"
        SLOT_1500 = "15:00", "03:00 PM"
        SLOT_1530 = "15:30", "03:30 PM"
        SLOT_1600 = "16:00", "04:00 PM"
        SLOT_1630 = "16:30", "04:30 PM"

    class PaymentStatus(models.TextChoices):
        PENDING = "Pending", "Pending"
        PAID = "Paid", "Paid"

    patient = models.ForeignKey(
        Patient,
        on_delete=models.CASCADE,
        related_name="appointments"
    )

    doctor = models.ForeignKey(
        Doctor,
        on_delete=models.CASCADE,
        related_name="appointments"
    )

    appointment_date = models.DateField()

    time_slot = models.CharField(
        max_length=5,
        choices=TimeSlot.choices
    )

    reason = models.TextField()

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING
    )

    payment_status = models.CharField(
        max_length=10,
        choices=PaymentStatus.choices,
        default=PaymentStatus.PENDING
    )

    payment_method = models.CharField(
        max_length=50,
        blank=True,
        null=True
    )

    transaction_id = models.CharField(
        max_length=100,
        blank=True,
        null=True
    )

    amount_paid = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        blank=True,
        null=True
    )

    appointment_number = models.CharField(
        max_length=50,
        unique=True,
        blank=True,
        null=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-appointment_date", "time_slot"]
        unique_together = [
            ("doctor", "appointment_date", "time_slot")
        ]

    def save(self, *args, **kwargs):
        # Automatically generate CNH-APT-YYYY-00001 format sequential number
        if not self.appointment_number:
            year = self.appointment_date.year if self.appointment_date else 2026
            last_appt = Appointment.objects.order_by("id").last()
            if last_appt:
                last_number = last_appt.id
            else:
                last_number = 0
            self.appointment_number = f"CNH-APT-{year}-{last_number + 1:05d}"
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.patient.patient_id} - Dr. {self.doctor.name}"


# ─────────────────────────────────────────────────────────────
# Medical Report
# ─────────────────────────────────────────────────────────────

class MedicalReport(models.Model):

    appointment = models.OneToOneField(
        Appointment,
        on_delete=models.CASCADE,
        related_name="medical_report"
    )

    diagnosis = models.TextField()

    prescription = models.TextField(
        blank=True
    )

    medicines = models.TextField(
        blank=True
    )

    tests_recommended = models.TextField(
        blank=True,
        verbose_name="Tests Recommended"
    )

    doctor_notes = models.TextField(
        blank=True
    )

    pdf_file = models.FileField(
        upload_to="reports/pdfs/",
        blank=True,
        null=True,
        verbose_name="PDF File"
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"Report - {self.appointment.patient.patient_id}"