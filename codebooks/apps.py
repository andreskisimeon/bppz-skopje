from django.apps import AppConfig


class CodebooksConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "codebooks"
    verbose_name = "Шифрарници"

    def ready(self):
        from audit.log import track

        from .models import CODEBOOK_MODELS

        for model in CODEBOOK_MODELS:
            track(model)
