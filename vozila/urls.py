from django.urls import path

from . import views

app_name = "vozila"

urlpatterns = [
    path("", views.dnevnik, name="dnevnik"),
    path("nov-izlez/", views.izlez_nov, name="izlez_nov"),
    path("izlez/<int:pk>/", views.izlez_uredi, name="izlez_uredi"),
    path("izlez/<int:pk>/vrati/", views.izlez_vrati, name="izlez_vrati"),
    path("izlez/<int:pk>/izbrisi/", views.izlez_izbrisi, name="izlez_izbrisi"),
    path("casovi/", views.casovi, name="casovi"),
    path("casovi/excel/", views.casovi_excel, name="casovi_excel"),
    path("spisok/", views.spisok, name="spisok"),
    path("spisok/novo/", views.vozilo_novo, name="vozilo_novo"),
    path("spisok/<int:pk>/", views.vozilo_uredi, name="vozilo_uredi"),
]
