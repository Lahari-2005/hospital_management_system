from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static
from django.contrib.auth import views as auth_views
from hospital.forms import PatientLoginForm

urlpatterns = [
    path('admin/', admin.site.urls),

    # ── Auth (login / logout) ──────────────────────────────
    path('login/',  auth_views.LoginView.as_view(template_name='login.html', authentication_form=PatientLoginForm),  name='login'),
    path('logout/', auth_views.LogoutView.as_view(),                           name='logout'),

    # ── Hospital app ───────────────────────────────────────
    path('', include('hospital.urls')),

] + static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)

