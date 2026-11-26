from django.apps import AppConfig


class AktivniConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "aktivni"
    verbose_name = "Активни пожари"

    def ready(self):
        from audit.log import track

        from . import models

        track(models.AktivenPozar, exclude=("updated_at",))
