from django.apps import AppConfig


class VozilaConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "vozila"
    verbose_name = "Возила"

    def ready(self):
        from audit.log import track

        from . import models

        for m in (models.Vozilo, models.Izlez):
            track(m, exclude=("updated_at",))
