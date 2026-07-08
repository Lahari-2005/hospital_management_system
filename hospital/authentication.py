from django.contrib.auth.backends import ModelBackend
from .models import Patient

class PatientIDBackend(ModelBackend):
    """
    Custom authentication backend that allows patients to log in using
    their automatically generated Patient ID (e.g. CNH000015) and password.
    """
    def authenticate(self, request, username=None, password=None, **kwargs):
        if not username:
            return None
        try:
            # Query the Patient by Patient ID (case-insensitive)
            patient = Patient.objects.get(patient_id__iexact=username)
            user = patient.user
            if user.check_password(password):
                return user
        except Patient.DoesNotExist:
            pass
        return None
