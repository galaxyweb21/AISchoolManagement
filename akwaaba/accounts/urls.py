from django.contrib.auth.views import LogoutView
from django.urls import path

from core.crud import crud_urls

from . import views

app_name = "accounts"
urlpatterns = [
    path("login/", views.Login.as_view(), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("register/", views.sign_up, name="register"),
    path("password/", views.ChangePassword.as_view(), name="password_change"),
    path("roles/", views.roles, name="roles"),
    path("roles/set/", views.roles_set, name="roles_set"),
    path("roles/reset/", views.roles_reset, name="roles_reset"),

    # New Profile routes
    path("profile/", views.my_profile, name="my_profile"),
    path("profile/<int:pk>/", views.view_profile, name="view_profile"),

] + crud_urls(views.CFGS)