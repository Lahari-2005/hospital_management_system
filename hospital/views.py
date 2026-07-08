import json
import io
import datetime
import random
from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.http import JsonResponse, FileResponse, HttpResponseForbidden
from django.utils.safestring import mark_safe
from django.core.exceptions import PermissionDenied

from .models import Doctor, Patient, Appointment, MedicalReport
from .forms import (
    PatientRegistrationForm,
    AppointmentBookingForm,
    UserUpdateForm,
    PatientProfileForm,
)



# ─────────────────────────────────────────────────────────────
# Home
# ─────────────────────────────────────────────────────────────

def home(request):
    doctors = Doctor.objects.filter(is_active=True)[:6]

    return render(request, "home.html", {
        "doctors": doctors,
    })


# ─────────────────────────────────────────────────────────────
# Doctor List
# ─────────────────────────────────────────────────────────────

def doctor_list(request):
    doctors = Doctor.objects.filter(is_active=True)

    return render(request, "doctor_list.html", {
        "doctors": doctors,
        "departments": Doctor.Department.choices,
    })


# ─────────────────────────────────────────────────────────────
# Register
# ─────────────────────────────────────────────────────────────

def register(request):
    if request.user.is_authenticated:
        return redirect("hospital:book_appointment")

    if request.method == "POST":

        form = PatientRegistrationForm(request.POST)

        if form.is_valid():

            user = form.save()

            patient = Patient.objects.create(user=user)

            # Log in using default model backend to avoid ambiguity with custom backend
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")

            messages.success(
                request,
                mark_safe(
                    "Registration Successful!<br>"
                    f"Your Patient ID is <strong>{patient.patient_id}</strong>.<br>"
                    "Please remember this ID."
                )
            )

            next_url = request.GET.get("next")
            if next_url:
                return redirect(next_url)
            return redirect("hospital:book_appointment")

    else:

        form = PatientRegistrationForm()

    return render(request, "register.html", {
        "form": form
    })



# ─────────────────────────────────────────────────────────────
# AJAX: Get Available Slots
# ─────────────────────────────────────────────────────────────

def get_available_slots(request):
    """
    AJAX endpoint.
    GET /get-available-slots/?doctor=<pk>&date=<YYYY-MM-DD>
    Returns JSON:
      {
        "booked": ["09:00", "10:30", ...],
        "all":    [["09:00", "09:00 AM"], ...]
      }
    """
    doctor_id = request.GET.get("doctor")
    date_str  = request.GET.get("date")

    if not doctor_id or not date_str:
        return JsonResponse({"booked": [], "all": Appointment.TimeSlot.choices})

    booked = list(
        Appointment.objects.filter(
            doctor_id=doctor_id,
            appointment_date=date_str,
        ).values_list("time_slot", flat=True)
    )

    all_slots = [[val, label] for val, label in Appointment.TimeSlot.choices]

    return JsonResponse({"booked": booked, "all": all_slots})


# ─────────────────────────────────────────────────────────────
# Book Appointment
# ─────────────────────────────────────────────────────────────

@login_required(login_url="/login/")
def book_appointment(request):

    # Retrieve optional ?doctor=id query parameter
    doctor_id = request.GET.get("doctor") or request.POST.get("doctor_prefill")

    # Ensure the logged-in user has a patient profile
    try:
        patient = request.user.patient_profile
    except Patient.DoesNotExist:
        messages.error(
            request,
            "No patient profile found for your account. Please contact support."
        )
        return redirect("hospital:home")

    # Pre-fetch the doctor if provided
    prefilled_doctor = None
    if doctor_id:
        try:
            prefilled_doctor = Doctor.objects.get(pk=doctor_id, is_active=True)
        except Doctor.DoesNotExist:
            doctor_id = None

    if request.method == "POST":

        form = AppointmentBookingForm(request.POST, doctor_id=doctor_id)

        if form.is_valid():

            # Save without committing so we can attach patient
            appointment        = form.save(commit=False)
            appointment.patient = patient
            appointment.status  = Appointment.Status.PENDING
            appointment.save()

            return redirect("hospital:appointment_payment", pk=appointment.pk)

    else:

        form = AppointmentBookingForm(doctor_id=doctor_id)

    # Build doctor metadata for JS (department → id mapping for filtering)
    doctors_data = list(
        Doctor.objects.filter(is_active=True).values(
            "id", "name", "department", "specialization",
            "experience", "consultation_fee", "available_days"
        )
    )
    for doc in doctors_data:
        if doc["consultation_fee"] is not None:
            doc["consultation_fee"] = float(doc["consultation_fee"])

    return render(request, "book_appointment.html", {
        "form":             form,
        "patient":          patient,
        "prefilled_doctor": prefilled_doctor,
        "doctor_id":        doctor_id,
        "doctors_json":     json.dumps(doctors_data),
        "departments":      Doctor.Department.choices,
    })


# ─────────────────────────────────────────────────────────────
# Appointment Payment (Simulated)
# ─────────────────────────────────────────────────────────────

@login_required(login_url="/login/")
def appointment_payment(request, pk):
    """
    Simulated checkout view displaying consulting fee breakdown (Consultation Fee, GST 5%, Total).
    Supports UPI QR toggle and handles the POST transaction registration to confirm appointment.
    """
    appointment = get_object_or_404(Appointment, pk=pk)

    # Security check: ensure current user matches appointment patient
    try:
        patient = request.user.patient_profile
    except Patient.DoesNotExist:
        return redirect("hospital:home")

    if appointment.patient != patient:
        messages.error(request, "You are not authorized to pay for this appointment.")
        return redirect("hospital:home")

    # If already paid, redirect straight to success page
    if appointment.payment_status == Appointment.PaymentStatus.PAID:
        return redirect("hospital:appointment_success", pk=appointment.pk)

    fee = appointment.doctor.consultation_fee
    gst = (fee * Decimal('0.05')).quantize(Decimal('0.01'))
    total = (fee + gst).quantize(Decimal('0.01'))

    if request.method == "POST":
        payment_method = request.POST.get("payment_method")
        transaction_id = request.POST.get("transaction_id")
        
        # Save transaction information
        appointment.payment_status = Appointment.PaymentStatus.PAID
        appointment.payment_method = payment_method or "Credit Card"
        appointment.transaction_id = transaction_id or f"TXN{datetime.datetime.now().strftime('%Y%m%d')}{random.randint(100000, 999999)}"
        appointment.amount_paid = total
        # The save() method will also auto-generate the appointment_number
        appointment.save()

        messages.success(
            request,
            f"Payment of ₹{total} received successfully! Appointment confirmed."
        )
        return redirect("hospital:appointment_success", pk=appointment.pk)

    return render(request, "appointment_payment.html", {
        "appointment": appointment,
        "fee": fee,
        "gst": gst,
        "total": total,
    })


# ─────────────────────────────────────────────────────────────
# Appointment Success
# ─────────────────────────────────────────────────────────────

@login_required(login_url="/login/")
def appointment_success(request, pk):


    appointment = get_object_or_404(Appointment, pk=pk)

    # Security: only allow the patient who booked to see this page
    try:
        patient = request.user.patient_profile
    except Patient.DoesNotExist:
        return redirect("hospital:home")

    if appointment.patient != patient:
        messages.error(request, "You are not authorized to view this appointment.")
        return redirect("hospital:home")

    return render(request, "appointment_success.html", {
        "appointment": appointment,
    })


# ─────────────────────────────────────────────────────────────
# Patient Dashboard
# ─────────────────────────────────────────────────────────────

@login_required(login_url="/login/")
def dashboard(request):
    try:
        patient = request.user.patient_profile
    except Patient.DoesNotExist:
        messages.error(request, "No patient profile found.")
        return redirect("hospital:home")

    appointments = Appointment.objects.filter(patient=patient).order_by("-appointment_date", "time_slot")

    upcoming_count = appointments.filter(status__in=[Appointment.Status.PENDING, Appointment.Status.CONFIRMED]).count()
    completed_count = appointments.filter(status=Appointment.Status.COMPLETED).count()
    cancelled_count = appointments.filter(status=Appointment.Status.CANCELLED).count()
    reports_count = MedicalReport.objects.filter(appointment__patient=patient).count()

    recent_appointment = appointments.exclude(status=Appointment.Status.CANCELLED).first()
    recent_doctor = f"Dr. {recent_appointment.doctor.name}" if recent_appointment else "N/A"

    return render(request, "dashboard.html", {
        "patient": patient,
        "appointments": appointments,
        "upcoming_count": upcoming_count,
        "completed_count": completed_count,
        "cancelled_count": cancelled_count,
        "reports_count": reports_count,
        "recent_doctor": recent_doctor,
    })


# ─────────────────────────────────────────────────────────────
# Medical Reports List
# ─────────────────────────────────────────────────────────────

@login_required(login_url="/login/")
def medical_reports(request):
    try:
        patient = request.user.patient_profile
    except Patient.DoesNotExist:
        messages.error(request, "No patient profile found.")
        return redirect("hospital:home")

    reports = MedicalReport.objects.filter(
        appointment__patient=patient
    ).order_by("-created_at")

    return render(request, "medical_reports.html", {
        "patient": patient,
        "reports": reports,
    })


# ─────────────────────────────────────────────────────────────
# Patient Profile Update
# ─────────────────────────────────────────────────────────────

@login_required(login_url="/login/")
def profile_view(request):
    try:
        patient = request.user.patient_profile
    except Patient.DoesNotExist:
        messages.error(request, "No patient profile found.")
        return redirect("hospital:home")

    if request.method == "POST":
        user_form = UserUpdateForm(request.POST, instance=request.user)
        patient_form = PatientProfileForm(request.POST, instance=patient)

        if user_form.is_valid() and patient_form.is_valid():
            user_form.save()
            patient_form.save()
            messages.success(request, "Your profile has been updated successfully!")
            return redirect("hospital:profile_view")
    else:
        user_form = UserUpdateForm(instance=request.user)
        patient_form = PatientProfileForm(instance=patient)

    return render(request, "profile.html", {
        "user_form": user_form,
        "patient_form": patient_form,
        "patient": patient,
    })


# ─────────────────────────────────────────────────────────────
# Medical Report Detail
# ─────────────────────────────────────────────────────────────

@login_required(login_url="/login/")
def report_detail(request, pk):
    try:
        patient = request.user.patient_profile
    except Patient.DoesNotExist:
        return redirect("hospital:home")

    report = get_object_or_404(MedicalReport, pk=pk)

    # Security: check if patient owns the appointment/report
    if report.appointment.patient != patient:
        raise PermissionDenied("You are not authorized to view this report.")

    return render(request, "report_detail.html", {
        "report": report,
    })


# ─────────────────────────────────────────────────────────────
# Download Report PDF
# ─────────────────────────────────────────────────────────────

@login_required(login_url="/login/")
def download_report_pdf(request, pk):
    try:
        patient = request.user.patient_profile
    except Patient.DoesNotExist:
        return HttpResponseForbidden("You are not authorized to view this report.")

    report = get_object_or_404(MedicalReport, pk=pk)

    # Security check
    if report.appointment.patient != patient:
        return HttpResponseForbidden("You are not authorized to view this report.")

    # Generate PDF using ReportLab
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=40,
        leftMargin=40,
        topMargin=40,
        bottomMargin=40
    )
    story = []

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=24,
        textColor=colors.HexColor("#0d6efd"),
        spaceAfter=6,
        alignment=1  # Center
    )
    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        textColor=colors.HexColor("#6c757d"),
        spaceAfter=15,
        alignment=1  # Center
    )
    heading_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=14,
        textColor=colors.HexColor("#198754"),
        spaceBefore=10,
        spaceAfter=6
    )
    body_style = ParagraphStyle(
        'Body',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#212529")
    )
    bold_label_style = ParagraphStyle(
        'BoldLabel',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor("#212529")
    )

    # Header
    story.append(Paragraph("CURANOVA HOSPITAL", title_style))
    story.append(Paragraph("Smart Healthcare & Patient Portal | Medical Report", subtitle_style))
    
    # Horizontal line
    line_table = Table([['']], colWidths=[520])
    line_table.setStyle(TableStyle([
        ('LINEBELOW', (0,0), (-1,-1), 1.5, colors.HexColor("#0d6efd")),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(line_table)
    story.append(Spacer(1, 15))

    # Meta grid
    patient_name = report.appointment.patient.user.get_full_name() or report.appointment.patient.user.username
    meta_data = [
        [
            Paragraph("Patient ID:", bold_label_style), Paragraph(report.appointment.patient.patient_id, body_style),
            Paragraph("Appointment ID:", bold_label_style), Paragraph(f"#{report.appointment.id:06d}", body_style)
        ],
        [
            Paragraph("Patient Name:", bold_label_style), Paragraph(patient_name, body_style),
            Paragraph("Doctor:", bold_label_style), Paragraph(f"Dr. {report.appointment.doctor.name}", body_style)
        ],
        [
            Paragraph("Email:", bold_label_style), Paragraph(report.appointment.patient.user.email, body_style),
            Paragraph("Department:", bold_label_style), Paragraph(report.appointment.doctor.department, body_style)
        ],
        [
            Paragraph("Date:", bold_label_style), Paragraph(report.appointment.appointment_date.strftime("%d %b %Y"), body_style),
            Paragraph("Time Slot:", bold_label_style), Paragraph(report.appointment.get_time_slot_display(), body_style)
        ]
    ]
    meta_table = Table(meta_data, colWidths=[90, 170, 100, 170])
    meta_table.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 6),
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f8f9fa")),
        ('PADDING', (0,0), (-1,-1), 8),
        ('BOX', (0,0), (-1,-1), 0.5, colors.HexColor("#e2e8f0")),
        ('INNERGRID', (0,0), (-1,-1), 0.5, colors.HexColor("#e2e8f0")),
    ]))
    story.append(meta_table)
    story.append(Spacer(1, 15))

    # Sections
    story.append(Paragraph("Diagnosis", heading_style))
    story.append(Paragraph(report.diagnosis.replace("\n", "<br/>") if report.diagnosis else "N/A", body_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Prescription", heading_style))
    story.append(Paragraph(report.prescription.replace("\n", "<br/>") if report.prescription else "N/A", body_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Medicines", heading_style))
    story.append(Paragraph(report.medicines.replace("\n", "<br/>") if report.medicines else "N/A", body_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Tests Recommended", heading_style))
    story.append(Paragraph(report.tests_recommended.replace("\n", "<br/>") if report.tests_recommended else "N/A", body_style))
    story.append(Spacer(1, 10))

    story.append(Paragraph("Doctor Notes", heading_style))
    story.append(Paragraph(report.doctor_notes.replace("\n", "<br/>") if report.doctor_notes else "N/A", body_style))
    story.append(Spacer(1, 20))

    # Signature line
    sig_line = Table([['']], colWidths=[520])
    sig_line.setStyle(TableStyle([
        ('LINEBELOW', (0,0), (-1,-1), 0.5, colors.HexColor("#cbd5e1")),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(sig_line)
    story.append(Spacer(1, 15))

    sig_data = [
        [Paragraph("", body_style), Paragraph("Authorized Signature", bold_label_style)],
        [Paragraph("", body_style), Paragraph("CuraNova Hospital Medical Authority", subtitle_style)]
    ]
    sig_table = Table(sig_data, colWidths=[340, 180])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (1,0), (1,-1), 'RIGHT'),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
    ]))
    story.append(sig_table)

    doc.build(story)
    buffer.seek(0)
    
    filename = f"Medical_Report_{report.appointment.patient.patient_id}_{report.appointment.id}.pdf"
    return FileResponse(buffer, as_attachment=True, filename=filename)


# ─────────────────────────────────────────────────────────────
# Download Appointment Receipt PDF
# ─────────────────────────────────────────────────────────────

@login_required(login_url="/login/")
def download_appointment_pdf(request, pk):
    """
    Generates a highly styled, single-page official hospital receipt.
    Includes CuraNova logo, patient/doctor blocks, GST bill itemization,
    transaction metadata, a QR placeholder, and emergency contact details.
    """
    try:
        patient = request.user.patient_profile
    except Patient.DoesNotExist:
        return HttpResponseForbidden("You are not authorized to view this appointment.")

    appointment = get_object_or_404(Appointment, pk=pk)

    # Security check
    if appointment.patient != patient:
        return HttpResponseForbidden("You are not authorized to view this appointment.")

    # Generate PDF using ReportLab
    from reportlab.lib.pagesizes import letter
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib import colors
    from reportlab.graphics.shapes import Drawing, Rect, Circle

    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=36,
        leftMargin=36,
        topMargin=36,
        bottomMargin=36
    )
    story = []

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=18,
        textColor=colors.HexColor("#0d6efd"),
        spaceAfter=2,
        leading=22
    )
    subtitle_style = ParagraphStyle(
        'DocSubtitle',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        textColor=colors.HexColor("#64748b"),
        leading=11
    )
    invoice_heading_style = ParagraphStyle(
        'InvHeading',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=14,
        textColor=colors.HexColor("#1e293b"),
        alignment=2, # Right
        leading=18
    )
    inv_meta_style = ParagraphStyle(
        'InvMeta',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        textColor=colors.HexColor("#475569"),
        alignment=2, # Right
        leading=11
    )
    section_title_style = ParagraphStyle(
        'SecTitle',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=10,
        textColor=colors.HexColor("#0d6efd"),
        spaceBefore=6,
        spaceAfter=4,
        leading=12
    )
    bold_label_style = ParagraphStyle(
        'BoldLabel',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#334155")
    )
    body_style = ParagraphStyle(
        'Body',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        leading=12,
        textColor=colors.HexColor("#475569")
    )
    instruction_text_style = ParagraphStyle(
        'InstructionText',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#475569")
    )

    # 1. CuraNova Vector Logo & Brand Header Table
    logo_drawing = Drawing(30, 30)
    logo_drawing.add(Circle(15, 15, 14, fillColor=colors.HexColor("#eff6ff"), strokeColor=colors.HexColor("#0d6efd"), strokeWidth=1.5))
    logo_drawing.add(Rect(12, 6, 6, 18, fillColor=colors.HexColor("#0d6efd"), strokeColor=None))
    logo_drawing.add(Rect(6, 12, 18, 6, fillColor=colors.HexColor("#0d6efd"), strokeColor=None))

    logo_text = [
        Paragraph("<b>CURANOVA HOSPITAL</b>", title_style),
        Paragraph("Smart Hospital & Healthcare Management Portal", subtitle_style)
    ]

    logo_table = Table([[logo_drawing, logo_text]], colWidths=[35, 230])
    logo_table.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))

    invoice_meta = [
        Paragraph("<b>RECEIPT & INVOICE</b>", invoice_heading_style),
        Paragraph(f"<b>Receipt No:</b> {appointment.transaction_id or 'N/A'}", inv_meta_style),
        Paragraph(f"<b>Date Issued:</b> {datetime.date.today().strftime('%d %b %Y')}", inv_meta_style),
        Paragraph(f"<b>Appt No:</b> {appointment.appointment_number or 'N/A'}", inv_meta_style),
    ]

    header_grid = Table([[logo_table, invoice_meta]], colWidths=[320, 220])
    header_grid.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 0),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(header_grid)
    story.append(Spacer(1, 8))

    # Add divider line
    line_table = Table([['']], colWidths=[540])
    line_table.setStyle(TableStyle([
        ('LINEBELOW', (0,0), (-1,-1), 1.5, colors.HexColor("#0d6efd")),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(line_table)
    story.append(Spacer(1, 8))

    # 2. Patient details vs Appointment details Grid
    patient_name = appointment.patient.user.get_full_name() or appointment.patient.user.username
    patient_info_content = [
        Paragraph("<b>PATIENT DETAILS</b>", section_title_style),
        Table([
            [Paragraph("Patient ID:", bold_label_style), Paragraph(appointment.patient.patient_id, body_style)],
            [Paragraph("Name:", bold_label_style), Paragraph(patient_name, body_style)],
            [Paragraph("Phone:", bold_label_style), Paragraph(appointment.patient.phone or "N/A", body_style)],
            [Paragraph("Email:", bold_label_style), Paragraph(appointment.patient.user.email or "N/A", body_style)],
        ], colWidths=[70, 180], style=[
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('LEFTPADDING', (0,0), (-1,-1), 0),
            ('RIGHTPADDING', (0,0), (-1,-1), 0),
            ('TOPPADDING', (0,0), (-1,-1), 2),
            ('BOTTOMPADDING', (0,0), (-1,-1), 2),
        ])
    ]

    appt_info_content = [
        Paragraph("<b>APPOINTMENT SUMMARY</b>", section_title_style),
        Table([
            [Paragraph("Doctor Name:", bold_label_style), Paragraph(f"Dr. {appointment.doctor.name}", body_style)],
            [Paragraph("Department:", bold_label_style), Paragraph(appointment.doctor.department, body_style)],
            [Paragraph("Date:", bold_label_style), Paragraph(appointment.appointment_date.strftime("%d %b %Y"), body_style)],
            [Paragraph("Time Slot:", bold_label_style), Paragraph(appointment.get_time_slot_display(), body_style)],
        ], colWidths=[80, 170], style=[
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('LEFTPADDING', (0,0), (-1,-1), 0),
            ('RIGHTPADDING', (0,0), (-1,-1), 0),
            ('TOPPADDING', (0,0), (-1,-1), 2),
            ('BOTTOMPADDING', (0,0), (-1,-1), 2),
        ])
    ]

    details_grid = Table([[patient_info_content, appt_info_content]], colWidths=[270, 270])
    details_grid.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 10),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(details_grid)
    story.append(Spacer(1, 8))

    # 3. Billing Calculations
    fee = appointment.doctor.consultation_fee
    cgst = (fee * Decimal('0.025')).quantize(Decimal('0.01'))
    sgst = (fee * Decimal('0.025')).quantize(Decimal('0.01'))
    gst = cgst + sgst
    total = appointment.amount_paid or (fee + gst)

    billing_header_style = ParagraphStyle(
        'BillHead',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        textColor=colors.white,
        leading=11
    )

    billing_header_right_style = ParagraphStyle(
        'BillHeadR',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=8.5,
        textColor=colors.white,
        alignment=2, # Right
        leading=11
    )

    billing_body_right_style = ParagraphStyle(
        'BillBodyR',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=8.5,
        textColor=colors.HexColor("#475569"),
        alignment=2, # Right
        leading=11
    )

    billing_total_label_style = ParagraphStyle(
        'BillTotalL',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9.5,
        textColor=colors.HexColor("#1e293b"),
        alignment=2, # Right
        leading=12
    )

    billing_total_val_style = ParagraphStyle(
        'BillTotalV',
        parent=styles['Normal'],
        fontName='Helvetica-Bold',
        fontSize=9.5,
        textColor=colors.HexColor("#0d6efd"),
        alignment=2, # Right
        leading=12
    )

    billing_data = [
        [Paragraph("S.No", billing_header_style), Paragraph("Description", billing_header_style), Paragraph("Amount", billing_header_right_style)],
        [Paragraph("1", body_style), Paragraph(f"Consultation Fee - Dr. {appointment.doctor.name} ({appointment.doctor.specialization})", body_style), Paragraph(f"₹{fee:.2f}", billing_body_right_style)],
        [Paragraph("2", body_style), Paragraph("Central GST (CGST) @ 2.5%", body_style), Paragraph(f"₹{cgst:.2f}", billing_body_right_style)],
        [Paragraph("3", body_style), Paragraph("State GST (SGST) @ 2.5%", body_style), Paragraph(f"₹{sgst:.2f}", billing_body_right_style)],
        ['', Paragraph("<b>Total Amount Paid (Inclusive of GST)</b>", billing_total_label_style), Paragraph(f"<b>₹{total:.2f}</b>", billing_total_val_style)]
    ]

    billing_table = Table(billing_data, colWidths=[40, 370, 130])
    billing_table.setStyle(TableStyle([
        ('BACKGROUND', (0,0), (-1,0), colors.HexColor("#0d6efd")),
        ('ALIGN', (0,0), (-1,-1), 'LEFT'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 4),
        ('TOPPADDING', (0,0), (-1,-1), 4),
        ('LEFTPADDING', (0,0), (-1,-1), 8),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
        ('GRID', (0,0), (-1,-2), 0.5, colors.HexColor("#cbd5e1")),
        ('BACKGROUND', (0,1), (-1,-2), colors.HexColor("#f8fafc")),
        ('LINEABOVE', (1,-1), (-1,-1), 1, colors.HexColor("#0d6efd")),
        ('BOTTOMPADDING', (0,-1), (-1,-1), 6),
        ('TOPPADDING', (0,-1), (-1,-1), 6),
    ]))

    story.append(Paragraph("<b>BILLING DETAILS</b>", section_title_style))
    story.append(Spacer(1, 2))
    story.append(billing_table)
    story.append(Spacer(1, 10))

    # 4. Payment verification block, QR code, and Instructions
    payment_card_content = [
        Paragraph("<b>PAYMENT TRANSACTION</b>", section_title_style),
        Table([
            [Paragraph("Payment Status:", bold_label_style), Paragraph(f"<font color='#155724'><b>{appointment.payment_status.upper()}</b></font>", body_style)],
            [Paragraph("Payment Method:", bold_label_style), Paragraph(appointment.payment_method or "N/A", body_style)],
            [Paragraph("Transaction ID:", bold_label_style), Paragraph(appointment.transaction_id or "N/A", body_style)],
            [Paragraph("Amount Charged:", bold_label_style), Paragraph(f"₹{total:.2f}", body_style)],
        ], colWidths=[100, 140], style=[
            ('VALIGN', (0,0), (-1,-1), 'TOP'),
            ('LEFTPADDING', (0,0), (-1,-1), 0),
            ('RIGHTPADDING', (0,0), (-1,-1), 0),
            ('TOPPADDING', (0,0), (-1,-1), 2),
            ('BOTTOMPADDING', (0,0), (-1,-1), 2),
        ])
    ]

    # QR Code Placeholder Box
    qr_data = [[Paragraph("<font size=7 color='#64748b'><b>Demo QR Code</b><br/>Academic Project Only</font>", styles['Normal'])]]
    qr_table = Table(qr_data, colWidths=[90], rowHeights=[90])
    qr_table.setStyle(TableStyle([
        ('ALIGN', (0,0), (-1,-1), 'CENTER'),
        ('VALIGN', (0,0), (-1,-1), 'MIDDLE'),
        ('BOX', (0,0), (-1,-1), 1, colors.HexColor("#94a3b8")),
        ('BACKGROUND', (0,0), (-1,-1), colors.HexColor("#f1f5f9")),
    ]))

    instructions_content = [
        Paragraph("<b>IMPORTANT INSTRUCTIONS</b>", section_title_style),
        Paragraph("• Please present this printed receipt or digital copy at the reception counter.", instruction_text_style),
        Paragraph("• Arrive at least 15 minutes prior to your preferred slot time.", instruction_text_style),
        Paragraph("• Please carry your previous health files and valid photo identity proof.", instruction_text_style),
        Paragraph("• In case of cancellations, contact customer support or do so via dashboard.", instruction_text_style),
    ]

    # Three-column layout for the bottom section
    bottom_grid = Table([[payment_card_content, instructions_content, qr_table]], colWidths=[200, 240, 100])
    bottom_grid.setStyle(TableStyle([
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('LEFTPADDING', (0,0), (-1,-1), 0),
        ('RIGHTPADDING', (0,0), (-1,-1), 8),
        ('BOTTOMPADDING', (0,0), (-1,-1), 0),
        ('TOPPADDING', (0,0), (-1,-1), 0),
    ]))
    story.append(bottom_grid)
    story.append(Spacer(1, 10))

    # 5. Footer & Signatures
    sig_table = Table([
        [Paragraph("", body_style), Paragraph("Authorized Signature", bold_label_style)],
        [Paragraph("", body_style), Paragraph("CuraNova Billing Authority", subtitle_style)]
    ], colWidths=[360, 180])
    sig_table.setStyle(TableStyle([
        ('ALIGN', (1,0), (1,-1), 'RIGHT'),
        ('VALIGN', (0,0), (-1,-1), 'TOP'),
        ('BOTTOMPADDING', (0,0), (-1,-1), 1),
        ('TOPPADDING', (0,0), (-1,-1), 1),
    ]))
    story.append(sig_table)
    story.append(Spacer(1, 6))

    # Emergency Contact and Thank you
    footer_text_style = ParagraphStyle(
        'FooterText',
        parent=styles['Normal'],
        fontName='Helvetica-Oblique',
        fontSize=8,
        textColor=colors.HexColor("#64748b"),
        alignment=1, # Center
        leading=11
    )

    story.append(Table([['']], colWidths=[540], style=[('LINEBELOW', (0,0), (-1,-1), 0.5, colors.HexColor("#cbd5e1"))]))
    story.append(Spacer(1, 4))
    story.append(Paragraph("<b>Emergency Call Centre:</b> +91 98765 43210 &nbsp;&nbsp;|&nbsp;&nbsp; <b>Email:</b> info@curanova.com &nbsp;&nbsp;|&nbsp;&nbsp; Vijayawada, AP", footer_text_style))
    story.append(Paragraph("Thank you for choosing CuraNova Hospital. We wish you a speedy recovery!", footer_text_style))

    doc.build(story)
    buffer.seek(0)
    filename = f"Appointment_Receipt_{appointment.appointment_number or appointment.id}.pdf"
    return FileResponse(buffer, as_attachment=True, filename=filename)