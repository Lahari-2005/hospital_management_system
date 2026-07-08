from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils import timezone
from datetime import timedelta

from hospital.models import Doctor, Patient, Appointment, MedicalReport
from hospital.forms import PatientRegistrationForm, AppointmentBookingForm


class CuraNovaBackendTests(TestCase):

    def setUp(self):
        # Create a test doctor
        self.doctor = Doctor.objects.create(
            name="Alice Smith",
            department=Doctor.Department.CARDIOLOGY,
            specialization="Cardiologist",
            qualification="MD",
            experience=10,
            consultation_fee=500.00,
            available_days="Monday,Tuesday,Wednesday,Thursday,Friday"
        )
        self.client = Client()

    def test_patient_registration_generates_unique_username_and_id(self):
        """
        Verify that registering patients automatically assigns them sequential usernames
        (patient1, patient2...) and sequential Patient IDs (CNH000001, CNH000002...).
        """
        # Register patient 1
        form_data_1 = {
            "first_name": "John",
            "last_name": "Doe",
            "email": "john@example.com",
            "password1": "SecurePass123!",
            "password2": "SecurePass123!"
        }
        form1 = PatientRegistrationForm(data=form_data_1)
        self.assertTrue(form1.is_valid(), form1.errors)
        user1 = form1.save()
        patient1 = Patient.objects.create(user=user1)

        self.assertEqual(user1.username, "patient1")
        self.assertEqual(patient1.patient_id, "CNH000001")

        # Register patient 2
        form_data_2 = {
            "first_name": "Jane",
            "last_name": "Smith",
            "email": "jane@example.com",
            "password1": "SecurePass123!",
            "password2": "SecurePass123!"
        }
        form2 = PatientRegistrationForm(data=form_data_2)
        self.assertTrue(form2.is_valid(), form2.errors)
        user2 = form2.save()
        patient2 = Patient.objects.create(user=user2)

        self.assertEqual(user2.username, "patient2")
        self.assertEqual(patient2.patient_id, "CNH000002")

    def test_custom_authentication_backend(self):
        """
        Test that patients can authenticate using their Patient ID and password.
        """
        user = User.objects.create_user(
            username="patient1",
            email="patient1@example.com",
            password="password123",
            first_name="John",
            last_name="Doe"
        )
        patient = Patient.objects.create(user=user)
        patient_id = patient.patient_id  # Should be CNH000001

        # Attempt to login via patient ID
        login_success = self.client.login(username=patient_id, password="password123")
        self.assertTrue(login_success)

        # Attempt to login with invalid password
        login_fail_pass = self.client.login(username=patient_id, password="wrong_password")
        self.assertFalse(login_fail_pass)

        # Attempt to login with non-existent Patient ID
        login_fail_id = self.client.login(username="CNH999999", password="password123")
        self.assertFalse(login_fail_id)

    def test_prevent_duplicate_appointments(self):
        """
        Ensure the same doctor cannot be booked at the same date and time slot.
        """
        user1 = User.objects.create_user(username="patient1", password="password123")
        patient1 = Patient.objects.create(user=user1)

        user2 = User.objects.create_user(username="patient2", password="password123")
        patient2 = Patient.objects.create(user=user2)

        booking_date = timezone.localdate() + timedelta(days=1)
        time_slot = "10:00"

        # Create first booking
        Appointment.objects.create(
            patient=patient1,
            doctor=self.doctor,
            appointment_date=booking_date,
            time_slot=time_slot,
            reason="Checkup"
        )

        # Validate duplicate check on AppointmentBookingForm for the second booking
        form_data = {
            "doctor": self.doctor.pk,
            "appointment_date": booking_date,
            "time_slot": time_slot,
            "reason": "Followup"
        }
        form = AppointmentBookingForm(data=form_data)
        self.assertFalse(form.is_valid())
        self.assertIn("time_slot", form.errors)
        self.assertTrue(any("already taken" in err for err in form.errors["time_slot"]))

    def test_redirect_to_registration_when_anonymous(self):
        """
        An anonymous user trying to access the booking page must be redirected to /login/
        and then returned to the booking page after registration.
        """
        book_url = reverse("hospital:book_appointment")
        response = self.client.get(book_url)

        # Check redirect status code
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)
        self.assertIn("next=%s" % book_url, response.url)

        # Submit registration with next URL
        register_url = reverse("hospital:register") + "?next=" + book_url
        form_data = {
            "first_name": "Bob",
            "last_name": "Taylor",
            "email": "bob@example.com",
            "password1": "BobSecure123!",
            "password2": "BobSecure123!"
        }
        response = self.client.post(register_url, data=form_data)

        # Verify it redirects to the booking page URL (stored in next)
        self.assertRedirects(response, book_url)

    def test_login_redirection_behavior(self):
        """
        Verify that login with next redirect works, and login without next redirects to home.
        """
        user = User.objects.create_user(username="patient1", password="password123")
        patient = Patient.objects.create(user=user)

        # Login without next -> should redirect to '/'
        response = self.client.post(reverse("login"), {
            "username": patient.patient_id,
            "password": "password123"
        })
        self.assertRedirects(response, "/")

        # Logout
        self.client.logout()

        # Login with next -> should redirect to next
        book_url = reverse("hospital:book_appointment")
        response = self.client.post(reverse("login") + "?next=" + book_url, {
            "username": patient.patient_id,
            "password": "password123"
        })
        self.assertRedirects(response, book_url)

    def test_dashboard_and_counts(self):
        """
        Verify dashboard displays correct appointment metrics and loads successfully.
        """
        user = User.objects.create_user(username="patient1", password="password123")
        patient = Patient.objects.create(user=user)
        self.client.login(username=patient.patient_id, password="password123")

        # Create one pending, one confirmed, one completed, one cancelled appointment
        Appointment.objects.create(
            patient=patient, doctor=self.doctor,
            appointment_date=timezone.localdate() + timedelta(days=1),
            time_slot="09:00", reason="Check", status=Appointment.Status.PENDING
        )
        Appointment.objects.create(
            patient=patient, doctor=self.doctor,
            appointment_date=timezone.localdate() + timedelta(days=2),
            time_slot="09:30", reason="Check", status=Appointment.Status.CONFIRMED
        )
        appt_completed = Appointment.objects.create(
            patient=patient, doctor=self.doctor,
            appointment_date=timezone.localdate() + timedelta(days=3),
            time_slot="10:00", reason="Check", status=Appointment.Status.COMPLETED
        )
        Appointment.objects.create(
            patient=patient, doctor=self.doctor,
            appointment_date=timezone.localdate() + timedelta(days=4),
            time_slot="10:30", reason="Check", status=Appointment.Status.CANCELLED
        )

        # Create a report for the completed appointment
        MedicalReport.objects.create(
            appointment=appt_completed, diagnosis="Cold", prescription="Rest",
            medicines="Paracetamol", tests_recommended="None", doctor_notes="N/A"
        )

        response = self.client.get(reverse("hospital:dashboard"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "dashboard.html")
        self.assertEqual(response.context["upcoming_count"], 2)
        self.assertEqual(response.context["completed_count"], 1)
        self.assertEqual(response.context["cancelled_count"], 1)
        self.assertEqual(response.context["reports_count"], 1)

    def test_profile_edit(self):
        """
        Verify that patients can successfully update their profile details.
        """
        user = User.objects.create_user(username="patient1", password="password123", first_name="Old", last_name="Name")
        patient = Patient.objects.create(user=user)
        self.client.login(username=patient.patient_id, password="password123")

        profile_data = {
            "first_name": "New",
            "last_name": "Name",
            "email": "new@example.com",
            "phone": "9999988888",
            "age": 30,
            "gender": "Male",
            "address": "123 New St"
        }

        response = self.client.post(reverse("hospital:profile_view"), data=profile_data)
        self.assertRedirects(response, reverse("hospital:profile_view"))

        user.refresh_from_db()
        patient.refresh_from_db()

        self.assertEqual(user.first_name, "New")
        self.assertEqual(user.email, "new@example.com")
        self.assertEqual(patient.phone, "9999988888")
        self.assertEqual(patient.age, 30)
        self.assertEqual(patient.gender, "Male")
        self.assertEqual(patient.address, "123 New St")

    def test_report_security_access_control(self):
        """
        Ensure patients cannot access reports belonging to other patients.
        """
        # Patient 1
        user1 = User.objects.create_user(username="patient1", password="password123")
        patient1 = Patient.objects.create(user=user1)

        # Patient 2
        user2 = User.objects.create_user(username="patient2", password="password123")
        patient2 = Patient.objects.create(user=user2)

        # Create completed appointment and report for Patient 2
        appt2 = Appointment.objects.create(
            patient=patient2, doctor=self.doctor,
            appointment_date=timezone.localdate() + timedelta(days=1),
            time_slot="09:00", status=Appointment.Status.COMPLETED
        )
        report2 = MedicalReport.objects.create(
            appointment=appt2, diagnosis="Flu"
        )

        # Log in as Patient 1
        self.client.login(username=patient1.patient_id, password="password123")

        # Try to view Patient 2's report -> should raise PermissionDenied
        response = self.client.get(reverse("hospital:report_detail", kwargs={"pk": report2.pk}))
        self.assertEqual(response.status_code, 403)

        # Try to download Patient 2's report -> should return Forbidden
        response = self.client.get(reverse("hospital:download_report_pdf", kwargs={"pk": report2.pk}))
        self.assertEqual(response.status_code, 403)

    def test_download_report_pdf_success(self):
        """
        Verify that downloading a report yields a successful PDF download response.
        """
        user = User.objects.create_user(username="patient1", password="password123")
        patient = Patient.objects.create(user=user)
        self.client.login(username=patient.patient_id, password="password123")

        appt = Appointment.objects.create(
            patient=patient, doctor=self.doctor,
            appointment_date=timezone.localdate() + timedelta(days=1),
            time_slot="09:00", status=Appointment.Status.COMPLETED
        )
        report = MedicalReport.objects.create(
            appointment=appt, diagnosis="Cold", prescription="Tea"
        )

        response = self.client.get(reverse("hospital:download_report_pdf", kwargs={"pk": report.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment", response["Content-Disposition"])

    def test_download_appointment_pdf_success(self):
        """
        Verify that downloading an appointment receipt yields a successful PDF download response.
        """
        user = User.objects.create_user(username="patient1", password="password123")
        patient = Patient.objects.create(user=user)
        self.client.login(username=patient.patient_id, password="password123")

        appt = Appointment.objects.create(
            patient=patient, doctor=self.doctor,
            appointment_date=timezone.localdate() + timedelta(days=1),
            time_slot="09:00", status=Appointment.Status.PENDING
        )

        response = self.client.get(reverse("hospital:download_appointment_pdf", kwargs={"pk": appt.pk}))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertIn("attachment", response["Content-Disposition"])

    def test_medical_reports_view_login_required(self):
        """
        Verify that accessing /medical-reports/ redirects anonymous users to login.
        """
        response = self.client.get(reverse("hospital:medical_reports"))
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response.url)

    def test_medical_reports_view_filtering_and_fields(self):
        """
        Verify that patients can only see their own medical reports and all fields are displayed.
        """
        # Create Patient 1
        user1 = User.objects.create_user(username="patient1", password="password123")
        patient1 = Patient.objects.create(user=user1)
        
        # Create Patient 2
        user2 = User.objects.create_user(username="patient2", password="password123")
        patient2 = Patient.objects.create(user=user2)
        
        # Create Completed Appointment and Report for Patient 1
        appt1 = Appointment.objects.create(
            patient=patient1, doctor=self.doctor,
            appointment_date=timezone.localdate() + timedelta(days=1),
            time_slot="09:00", status=Appointment.Status.COMPLETED
        )
        report1 = MedicalReport.objects.create(
            appointment=appt1, diagnosis="Heart murmur", prescription="Rest and medication",
            medicines="Aspirin 75mg once daily", tests_recommended="Echocardiogram",
            doctor_notes="Take rest, follow up in 2 weeks"
        )

        # Create Completed Appointment and Report for Patient 2
        appt2 = Appointment.objects.create(
            patient=patient2, doctor=self.doctor,
            appointment_date=timezone.localdate() + timedelta(days=1),
            time_slot="09:30", status=Appointment.Status.COMPLETED
        )
        report2 = MedicalReport.objects.create(
            appointment=appt2, diagnosis="Flu", prescription="Flu fluids",
            medicines="Paracetamol", tests_recommended="None", doctor_notes="Rest well"
        )

        # Log in as Patient 1
        self.client.login(username=patient1.patient_id, password="password123")

        response = self.client.get(reverse("hospital:medical_reports"))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "medical_reports.html")
        
        # Patient 1 reports should be in the list, Patient 2's reports should NOT be there
        self.assertContains(response, f"Appointment ID: #{appt1.id:06d}")
        self.assertContains(response, "Dr. Alice Smith")
        self.assertContains(response, "Cardiology")
        self.assertContains(response, "Heart murmur")
        self.assertContains(response, "Rest and medication")
        self.assertContains(response, "Aspirin 75mg once daily")
        self.assertContains(response, "Echocardiogram")
        self.assertContains(response, "Take rest, follow up in 2 weeks")
        
        # Check Patient 2 content is NOT present
        self.assertNotContains(response, "Flu")

    def test_medical_reports_empty_state(self):
        """
        Verify that a patient with no medical reports gets a friendly empty state message.
        """
        user = User.objects.create_user(username="patient1", password="password123")
        patient = Patient.objects.create(user=user)
        self.client.login(username=patient.patient_id, password="password123")

        response = self.client.get(reverse("hospital:medical_reports"))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "You don't have any medical reports yet.")




