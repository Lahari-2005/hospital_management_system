from django import forms
from django.contrib.auth.models import User
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.utils import timezone

from .models import Doctor, Patient, Appointment


# ─────────────────────────────────────────────────────────────
# Patient Registration Form
# ─────────────────────────────────────────────────────────────

class PatientRegistrationForm(UserCreationForm):

    first_name = forms.CharField(
        max_length=100,
        label="First Name",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "First Name"
        })
    )

    last_name = forms.CharField(
        max_length=100,
        label="Last Name",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Last Name"
        })
    )

    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={
            "class": "form-control",
            "placeholder": "Email Address"
        })
    )

    password1 = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Password"
        })
    )

    password2 = forms.CharField(
        label="Confirm Password",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Confirm Password"
        })
    )

    class Meta:
        model = User
        fields = (
            "first_name",
            "last_name",
            "email",
            "password1",
            "password2",
        )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Remove username field completely
        if "username" in self.fields:
            self.fields.pop("username")

    def save(self, commit=True):

        user = super().save(commit=False)

        # Generate a unique username
        count = User.objects.count() + 1
        username = f"patient{count}"

        while User.objects.filter(username=username).exists():
            count += 1
            username = f"patient{count}"

        user.username = username
        user.email = self.cleaned_data["email"]
        user.first_name = self.cleaned_data["first_name"]
        user.last_name = self.cleaned_data["last_name"]

        if commit:
            user.save()

        return user


# ─────────────────────────────────────────────────────────────
# Patient Login Form
# ─────────────────────────────────────────────────────────────

class PatientLoginForm(AuthenticationForm):

    username = forms.CharField(
        label="Patient ID",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "CNH000001",
            "id": "id_username"
        })
    )

    password = forms.CharField(
        label="Password",
        widget=forms.PasswordInput(attrs={
            "class": "form-control",
            "placeholder": "Password",
            "id": "id_password"
        })
    )



# ─────────────────────────────────────────────────────────────
# Appointment Booking Form  (ModelForm)
# ─────────────────────────────────────────────────────────────

class AppointmentBookingForm(forms.ModelForm):
    """
    ModelForm for Appointment.
    - patient is auto-assigned from the view (excluded here).
    - department is a UI-only field used to filter the doctor dropdown (JS).
    - doctor can be pre-filled via a ?doctor=<pk> query parameter.
    - appointment_date rejects past dates server-side.
    - double-booking is caught in clean() with a clear per-field message.
    """

    # ── UI-only department filter (not a model field) ──────────
    department = forms.ChoiceField(
        choices=[("", "All Departments")] + list(Doctor.Department.choices),
        required=False,
        label="Filter by Department",
        widget=forms.Select(attrs={
            "class": "form-select",
            "id": "id_department",
        }),
    )

    class Meta:
        model = Appointment
        fields = ["doctor", "appointment_date", "time_slot", "reason"]
        widgets = {
            "doctor": forms.Select(attrs={
                "class": "form-select",
                "id": "id_doctor",
            }),
            "appointment_date": forms.DateInput(attrs={
                "class": "form-control",
                "type": "date",
                "id": "id_appointment_date",
            }),
            "time_slot": forms.Select(attrs={
                "class": "form-select",
                "id": "id_time_slot",
            }),
            "reason": forms.Textarea(attrs={
                "class": "form-control",
                "rows": 4,
                "placeholder": "Briefly describe your symptoms or reason for visit (optional)",
                "id": "id_reason",
            }),
        }
        labels = {
            "doctor": "Consulting Doctor",
            "appointment_date": "Appointment Date",
            "time_slot": "Preferred Time Slot",
            "reason": "Reason for Visit",
        }
        error_messages = {
            "doctor": {
                "required": "Please select a doctor before proceeding.",
                "invalid_choice": "The selected doctor is not valid. Please choose from the list.",
            },
            "appointment_date": {
                "required": "An appointment date is required.",
                "invalid": "Enter a valid date in YYYY-MM-DD format.",
            },
            "time_slot": {
                "required": "Please select a preferred time slot.",
                "invalid_choice": "The selected time slot is not available.",
            },
        }

    def __init__(self, *args, **kwargs):
        doctor_id   = kwargs.pop("doctor_id", None)
        super().__init__(*args, **kwargs)

        # Only show active doctors
        self.fields["doctor"].queryset = Doctor.objects.filter(is_active=True)
        self.fields["doctor"].empty_label = "── Select a Doctor ──"

        # reason is optional
        self.fields["reason"].required = False

        # Pre-fill doctor if ?doctor= param was supplied
        if doctor_id:
            try:
                doctor = Doctor.objects.get(pk=doctor_id, is_active=True)
                self.fields["doctor"].initial = doctor
            except Doctor.DoesNotExist:
                pass

    # ── Field-level validation ─────────────────────────────────

    def clean_appointment_date(self):
        date = self.cleaned_data.get("appointment_date")
        if date and date < timezone.localdate():
            raise forms.ValidationError(
                "You cannot book an appointment for a past date. "
                "Please select today or a future date."
            )
        return date

    # ── Cross-field: double-booking check ─────────────────────

    def clean(self):
        cleaned_data = super().clean()
        doctor           = cleaned_data.get("doctor")
        appointment_date = cleaned_data.get("appointment_date")
        time_slot        = cleaned_data.get("time_slot")

        if doctor and appointment_date and time_slot:
            already_booked = Appointment.objects.filter(
                doctor=doctor,
                appointment_date=appointment_date,
                time_slot=time_slot,
            ).exists()

            if already_booked:
                # Attach error directly to time_slot so it highlights that field
                self.add_error(
                    "time_slot",
                    f"This slot is already taken with Dr. {doctor.name} on "
                    f"{appointment_date.strftime('%d %b %Y')}. "
                    f"Please choose a different time slot."
                )

        return cleaned_data


# ─────────────────────────────────────────────────────────────
# Patient Profile Forms
# ─────────────────────────────────────────────────────────────

class UserUpdateForm(forms.ModelForm):
    first_name = forms.CharField(
        max_length=150,
        label="First Name",
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "First Name"})
    )
    last_name = forms.CharField(
        max_length=150,
        label="Last Name",
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Last Name"})
    )
    email = forms.EmailField(
        label="Email",
        widget=forms.EmailInput(attrs={"class": "form-control", "placeholder": "Email Address"})
    )

    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]


class PatientProfileForm(forms.ModelForm):
    phone = forms.CharField(
        max_length=15,
        required=False,
        label="Phone Number",
        widget=forms.TextInput(attrs={"class": "form-control", "placeholder": "Phone Number"})
    )
    age = forms.IntegerField(
        required=False,
        label="Age",
        widget=forms.NumberInput(attrs={"class": "form-control", "placeholder": "Age", "min": 0})
    )
    gender = forms.ChoiceField(
        choices=[("", "Select Gender"), ("Male", "Male"), ("Female", "Female"), ("Other", "Other")],
        required=False,
        label="Gender",
        widget=forms.Select(attrs={"class": "form-select"})
    )
    address = forms.CharField(
        required=False,
        label="Address",
        widget=forms.Textarea(attrs={"class": "form-control", "placeholder": "Address", "rows": 3})
    )

    class Meta:
        model = Patient
        fields = ["phone", "age", "gender", "address"]