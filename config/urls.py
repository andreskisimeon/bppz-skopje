from django.contrib import admin
from django.urls import include, path

from core.views import robots_txt

urlpatterns = [
    path("robots.txt", robots_txt),
    path("", include("accounts.urls")),
    path("", include("core.urls")),
    path("sifrarnici/", include("codebooks.urls")),
    path("admin/", admin.site.urls),
]
