from django.apps import AppConfig


class P2Config(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "p2"
    verbose_name = "Листови П-2"

    def ready(self):
        from audit.log import track

        from . import models

        track(models.Pozar2, exclude=("created_at", "updated_at", "updated_by"))
        for grid in models.GRIDS:
            track(grid.model)
