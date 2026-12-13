from django.urls import path

from . import views

app_name = "aktivni"

urlpatterns = [
    path("", views.karta, name="karta"),
    path("podatoci/", views.podatoci, name="podatoci"),
    path("karta/<int:z>/<int:x>/<int:y>.mvt", views.tile, name="tile"),
    path("istorija/", views.istorija, name="istorija"),
    path("nov/", views.nov, name="nov"),
    path("adresa/", views.adresa, name="adresa"),
    path("najdi/", views.najdi, name="najdi"),
    path("dezurna/", views.dezurna, name="dezurna"),
    path("<int:pk>/", views.detali, name="detali"),
    path("<int:pk>/uredi/", views.uredi, name="uredi"),
    path("<int:pk>/status/", views.status, name="status"),
    path("<int:pk>/telegram/", views.telegram_povtorno, name="telegram"),
    path("<int:pk>/izbrisi/", views.izbrisi, name="izbrisi"),
]
