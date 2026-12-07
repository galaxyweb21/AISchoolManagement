from django.urls import path, include
from django.contrib.auth import views as auth_views
from rest_framework.routers import DefaultRouter
from .views import *

app_name = "accounts"

router = DefaultRouter()
router.register("users", UserViewSet, basename="user")
router.register("doctors", DoctorProfileViewSet, basename="doctor")
router.register("nurses", NurseProfileViewSet, basename="nurse")
router.register("patient-profiles", PatientProfileViewSet, basename="patient-profile")

urlpatterns = [
    # HTML auth
    path("login/", auth_views.LoginView.as_view(
        template_name="accounts/login.html"
    ), name="login"),
    path("logout/", auth_views.LogoutView.as_view(
        template_name="accounts/logout.html"
    ), name="logout"),

    path("staff/", staff_list, name="staff_list"),
    path("staff/register/", register_staff, name="register_staff"),
    path("staff/", staff_list, name="staff_list"),
    path("staff/register/", register_staff, name="register_staff"),
    path("staff/<int:pk>/edit/", edit_staff, name="edit_staff"),
    path("staff/<int:pk>/toggle/", toggle_staff_status, name="toggle_staff_status"),

    # API
    path("api/", include(router.urls)),
]