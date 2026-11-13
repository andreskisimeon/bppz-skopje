from django.urls import path

from . import views

app_name = "p1"

urlpatterns = [
    path("", views.lista, name="lista"),
    path("nov/", views.nov, name="nov"),
    path("<int:pk>/", views.uredi, name="uredi"),
    path("<int:pk>/izbrisi/", views.izbrisi, name="izbrisi"),
    path("<int:pk>/pecati/", views.pecati, name="pecati"),
    path("<int:pk>/pdf/", views.pdf, name="pdf"),
    path("<int:pk>/dokumenti/", views.dodadi_dokumenti, name="dokumenti"),
]
