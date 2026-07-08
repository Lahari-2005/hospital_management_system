from django.urls import path
from . import views

app_name = "hospital"

urlpatterns = [

    path("", views.home, name="home"),

    path("doctors/", views.doctor_list, name="doctor_list"),

    path("register/", views.register, name="register"),

    path("book-appointment/", views.book_appointment, name="book_appointment"),

    path("appointment/<int:pk>/payment/", views.appointment_payment, name="appointment_payment"),

    path("appointment-success/<int:pk>/", views.appointment_success, name="appointment_success"),

    path("ajax/available-slots/", views.get_available_slots, name="get_available_slots"),

    path("dashboard/", views.dashboard, name="dashboard"),

    path("medical-reports/", views.medical_reports, name="medical_reports"),

    path("profile/", views.profile_view, name="profile_view"),

    path("report/<int:pk>/", views.report_detail, name="report_detail"),

    path("download-report/<int:pk>/", views.download_report_pdf, name="download_report_pdf"),

    path("download-appointment/<int:pk>/", views.download_appointment_pdf, name="download_appointment_pdf"),

]