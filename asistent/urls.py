from django.urls import path

from . import views

app_name = "asistent"

urlpatterns = [
    path("", views.pocetok, name="pocetok"),
    path("prasaj/", views.prasaj, name="prasaj"),
    path("<int:pk>/", views.razgovor_, name="razgovor"),
    path("<int:pk>/sostojba/", views.sostojba, name="sostojba"),
    path("<int:pk>/excel/<int:n>/", views.excel, name="excel"),
]
