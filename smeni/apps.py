from django.apps import AppConfig


class SmeniConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "smeni"
    verbose_name = "Распоред на смени"

    def ready(self):
        from audit.log import track

        from . import models

        for m in (models.Smena, models.Postavki, models.Vraboten, models.Praznik, models.Otsustvo, models.IzmenaDen, models.Zamena):
            track(m)
