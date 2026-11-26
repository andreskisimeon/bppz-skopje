from django.urls import path

from . import views

app_name = "smeni"

urlpatterns = [
    path("", views.pregled, name="pregled"),
    path("casovi/", views.casovi, name="casovi"),
    path("casovi/den/", views.casovi_den, name="casovi_den"),
    path("casovi/pecati/", views.casovi_pecati, name="casovi_pecati"),
    path("casovi/pdf/", views.casovi_pdf, name="casovi_pdf"),
    path("casovi/excel/", views.casovi_excel, name="casovi_excel"),
    path("vraboteni/", views.vraboteni, name="vraboteni"),
    path("vraboteni/nov/", views.vraboten_nov, name="vraboten_nov"),
    path("vraboteni/<int:pk>/", views.vraboten_uredi, name="vraboten_uredi"),
    path("otsustva/", views.otsustva, name="otsustva"),
    path("otsustva/novo/", views.otsustvo_novo, name="otsustvo_novo"),
    path("otsustva/<int:pk>/", views.otsustvo_uredi, name="otsustvo_uredi"),
    path("otsustva/<int:pk>/izbrisi/", views.otsustvo_izbrisi, name="otsustvo_izbrisi"),
    path("praznici/", views.praznici, name="praznici"),
    path("zameni/", views.zameni, name="zameni"),
    path("den/", views.den, name="den"),
    path("vraboteni/<int:pk>/karton/", views.karton, name="karton"),
]
