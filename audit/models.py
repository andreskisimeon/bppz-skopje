from django.conf import settings
from django.contrib.contenttypes.models import ContentType
from django.db import models


class AuditEntry(models.Model):
    """
    One row per security-relevant event or data change. Append-only: the database
    refuses UPDATE and DELETE on this table (see migration 0002).
    """

    class Action(models.TextChoices):
        CREATE = "create", "Креирање"
        UPDATE = "update", "Измена"
        DELETE = "delete", "Бришење"
        VIEW = "view", "Преглед"
        EXPORT = "export", "Преглед во Excel / PDF"
        LOGIN_PASSWORD = "login_password", "Најава: лозинка точна"
        LOGIN_FAILED = "login_failed", "Најава: погрешна лозинка"
        LOGIN_2STEP = "login_2step", "Најава: код точен"
        LOGIN_2STEP_FAILED = "login_2step_failed", "Најава: погрешен код"
        TWO_STEP_ENROLLED = "2step_enrolled", "Поставена апликација за автентикација"
        TWO_STEP_RESET = "2step_reset", "Ресетирана апликација за автентикација"
        LOCKED_OUT = "locked_out", "Сметката е заклучена"
        PASSWORD_CHANGED = "password_changed", "Сменета лозинка"
        LOGOUT = "logout", "Одјава"

    timestamp = models.DateTimeField("време", auto_now_add=True, db_index=True)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="корисник",
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name="+",
    )
    username = models.CharField("корисничко име", max_length=150, blank=True)
    action = models.CharField("дејство", max_length=32, choices=Action.choices, db_index=True)
    content_type = models.ForeignKey(
        ContentType, verbose_name="вид запис", on_delete=models.PROTECT, null=True, blank=True
    )
    object_id = models.CharField("ID на запис", max_length=64, blank=True)
    object_repr = models.CharField("запис", max_length=255, blank=True)
    changes = models.JSONField("промени", default=dict, blank=True)
    ip_address = models.GenericIPAddressField("IP адреса", null=True, blank=True)
    path = models.CharField("страница", max_length=255, blank=True)

    class Meta:
        verbose_name = "запис во дневникот"
        verbose_name_plural = "дневник на активности"
        ordering = ["-timestamp", "-id"]
        indexes = [models.Index(fields=["content_type", "object_id"])]

    def __str__(self):
        return f"{self.timestamp:%Y-%m-%d %H:%M:%S} {self.username or '-'} {self.get_action_display()} {self.object_repr}"
