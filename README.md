# 🏥 CuraNova - Hospital Appointment Portal

CuraNova is a modern Hospital Appointment Management System built using Django. It enables patients to register, log in, book appointments with doctors, manage their profiles, download appointment confirmations, and view appointment history through a user-friendly interface.

---

## ✨ Features

### 👤 Authentication
- User Registration
- User Login & Logout
- Secure Authentication
- Patient Profile Management

### 🩺 Doctor Management
- View Available Doctors
- Doctor Profiles
- Department-wise Doctors

### 📅 Appointment Management
- Book Appointment
- Dynamic Available Time Slots
- Appointment Confirmation
- Appointment History Dashboard
- Appointment Status Tracking

### 👤 Patient Dashboard
- View Appointment History
- Track Appointment Status
- Update Profile
- View Medical Reports
- Download Medical Report PDF

### 📄 Medical Reports
- Admin-generated Medical Reports
- Patients can View Medical Reports
- Download Medical Report PDF
- Download Appointment Confirmation PDF

### 👨‍💼 Admin Features
- Django Admin Dashboard
- Manage Doctors
- Manage Patients
- Manage Appointments
- Create & Manage Medical Reports
- Upload Medical Report PDFs

### 💻 User Experience
- Responsive Design
- Clean Modern UI
- Easy Navigation
- Authentication-based Access Control

---

## 🛠️ Tech Stack

### Backend
- Django 6
- Python 3.12

### Frontend
- HTML5
- CSS3
- JavaScript
- Bootstrap

### Database
- SQLite3

### PDF Generation
- ReportLab

---

## 📂 Project Structure

```
Hospital_Appointment_Portal/
│
├── hospital/
│   ├── models.py
│   ├── views.py
│   ├── forms.py
│   ├── urls.py
│   ├── admin.py
│
├── templates/
├── static/
├── media/
├── hospital_portal/
├── manage.py
├── requirements.txt
└── README.md
```

---

## 🚀 Installation

### Clone Repository

```bash
git clone https://github.com/your-username/CuraNova.git
```

### Move into Project

```bash
cd CuraNova
```

### Create Virtual Environment

```bash
python -m venv venv
```

### Activate Virtual Environment

Windows

```bash
venv\Scripts\activate
```

Linux / Mac

```bash
source venv/bin/activate
```

### Install Dependencies

```bash
pip install -r requirements.txt
```

### Apply Migrations

```bash
python manage.py migrate
```

### Create Superuser

```bash
python manage.py createsuperuser
```

### Run Server

```bash
python manage.py runserver
```

Open

```
http://127.0.0.1:8000/
```

---

## 📸 Application Screenshots

### 🏠 Home Page
The landing page provides an overview of the hospital portal along with navigation to doctors, registration, login, and appointment booking.

![Home](screenshots/home.png)

---

### 👤 User Registration
New patients can create an account before booking appointments.

![Register](screenshots/register.png)

---

### 🔐 User Login
Registered patients can securely log in to access their dashboard and appointments.

![Login](screenshots/login.png)

---

### 👨‍⚕️ Doctors Directory
Browse available doctors along with their departments and specialties.

![Doctors](screenshots/doctors.png)

---

### 📅 Appointment Booking
Patients can choose a doctor, select an available date and time slot, and confirm their appointment.

![Book Appointment](screenshots/book_appointment.png)

---

### 💳 Payment Simulation
A demo payment page displaying appointment summary and payment confirmation.

![Payment](screenshots/payment.png)

---

### 📊 Patient Dashboard
Patients can view appointment history, profile details, and appointment status.

![Dashboard](screenshots/dashboard.png)

---

### 🩺 Medical Reports

Patients can securely view medical reports added by the hospital administrator and download them as PDF documents.

![Medical Reports](screenshots/medical_report.png)

---

### ✅ Appointment Confirmation
Confirmation page displayed after successful appointment booking.

![Appointment Success](screenshots/success.png)
### Appointment PDF

![PDF](screenshots/pdf.png)

---

### 📄 Medical Report PDF

Download a professionally formatted medical report in PDF format.

![Medical Report PDF](screenshots/medical_report_pdf.png)

---

### Django Admin

![Admin](screenshots/admin.png)

---

## Future Enhancements

- Online Payment Integration
- Email Appointment Confirmation
- SMS Notifications
- Prescription Management
- Multi-Hospital Support
- AI Chat Assistant

---

## Author

**Lakshmi Lahari Dasari**

---

## License

This project is developed for educational purposes.