from django.apps import AppConfig


class P1Config(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "p1"
    verbose_name = "Листови П-1"

    def ready(self):
        from django.db.models.signals import m2m_changed

        from audit.log import track

        from . import models, signals

        track(models.Pozar, exclude=("created_at", "updated_at", "updated_by"))
        track(models.PozarUcesnik)
        m2m_changed.connect(signals.teskotii_changed, sender=models.Pozar.teskotii.through, dispatch_uid="p1.teskotii")
