from django.apps import AppConfig
from django.db.models.signals import post_migrate


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"
    verbose_name = "Корисници и улоги"

    def ready(self):
        # Run once, after the last app (codebooks) has its permissions created.
        post_migrate.connect(_sync_roles_once, dispatch_uid="accounts.sync_roles")


def _sync_roles_once(sender, **kwargs):
    if sender.name != "codebooks":
        return
    from . import roles

    roles.sync_roles()
