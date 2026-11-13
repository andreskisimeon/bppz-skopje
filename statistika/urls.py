from django.urls import path

from . import views

app_name = "statistika"

urlpatterns = [
    path("", views.index, name="index"),
    path("<slug:key>/", views.report, name="report"),
    path("<slug:key>/excel/", views.excel, name="excel"),
]
