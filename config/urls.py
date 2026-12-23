from django.contrib import admin
from django.urls import include, path

from core.views import robots_txt

urlpatterns = [
    path("robots.txt", robots_txt),
    path("", include("accounts.urls")),
    path("", include("core.urls")),
    path("sifrarnici/", include("codebooks.urls")),
    path("p1/", include("p1.urls")),
    path("p2/", include("p2.urls")),
    path("dokumenti/", include("dokumenti.urls")),
    path("statistika/", include("statistika.urls")),
    path("smeni/", include("smeni.urls")),
    path("aktivni/", include("aktivni.urls")),
    path("vozila/", include("vozila.urls")),
    path("asistent/", include("asistent.urls")),
    path("admin/", admin.site.urls),
]
