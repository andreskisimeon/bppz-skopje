from django.apps import AppConfig


class AuditConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "audit"
    verbose_name = "Дневник на активности"

    def ready(self):
        from django.contrib.auth import get_user_model
        from django.contrib.auth.models import Group

        from . import signals  # noqa: F401
        from .log import track

        # Password hashes and the last-login timestamp never go into the log;
        # password changes are logged as their own event instead.
        User = get_user_model()
        track(User, exclude=("password", "last_login"))
        # Roles and extra permissions are many-to-many: not seen by track(), logged here.
        from django.db.models.signals import m2m_changed

        for name, through in (("groups", User.groups.through), ("user_permissions", User.user_permissions.through)):
            m2m_changed.connect(signals.roles_changed(name), sender=through, dispatch_uid=f"audit.user.{name}", weak=False)
        # What a role may do (Group.permissions).
        m2m_changed.connect(signals.roles_changed("permissions"), sender=Group.permissions.through,
                            dispatch_uid="audit.group.permissions", weak=False)
