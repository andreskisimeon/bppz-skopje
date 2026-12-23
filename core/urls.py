from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("", views.home, name="home"),
    path("sostojba/", views.board, name="board"),
    path("ziv/", views.ping, name="ping"),
]
