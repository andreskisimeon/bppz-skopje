from django.apps import AppConfig


class AuditConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "audit"
    verbose_name = "Дневник на активности"

    def ready(self):
        from django.contrib.auth import get_user_model

        from . import signals  # noqa: F401
        from .log import track

        # Password hashes and the last-login timestamp never go into the log;
        # password changes are logged as their own event instead.
        track(get_user_model(), exclude=("password", "last_login"))
