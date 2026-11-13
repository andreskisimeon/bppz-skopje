from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("login/", views.LoginView.as_view(), name="login"),
    path("login/code/", views.verify, name="verify"),
    path("login/setup/", views.setup, name="setup"),
    path("password/", views.PasswordChangeView.as_view(), name="password_change"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
]
