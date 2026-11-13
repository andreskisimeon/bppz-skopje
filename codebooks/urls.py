from django.urls import path

from . import views

app_name = "codebooks"

urlpatterns = [
    path("", views.index, name="index"),
    path("<str:table>/", views.detail, name="detail"),
]
