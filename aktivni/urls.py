from django.urls import path

from . import views

app_name = "aktivni"

urlpatterns = [
    path("", views.karta, name="karta"),
    path("podatoci/", views.podatoci, name="podatoci"),
    path("istorija/", views.istorija, name="istorija"),
    path("nov/", views.nov, name="nov"),
    path("adresa/", views.adresa, name="adresa"),
    path("dezurna/", views.dezurna, name="dezurna"),
    path("<int:pk>/", views.detali, name="detali"),
    path("<int:pk>/uredi/", views.uredi, name="uredi"),
    path("<int:pk>/status/", views.status, name="status"),
    path("<int:pk>/izbrisi/", views.izbrisi, name="izbrisi"),
]
