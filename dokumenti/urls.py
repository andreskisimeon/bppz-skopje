from django.urls import path

from . import views

app_name = "dokumenti"

urlpatterns = [
    path("<int:pk>/", views.otvori, name="otvori"),
    path("<int:pk>/izbrisi/", views.izbrisi, name="izbrisi"),
]
