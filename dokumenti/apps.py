from django.apps import AppConfig


class DokumentiConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "dokumenti"
    verbose_name = "Документи"

    def ready(self):
        from audit.log import track

        from .models import Dokument

        track(Dokument)
