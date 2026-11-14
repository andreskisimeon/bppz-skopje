from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    """Brigade staff account. Accounts are created by an administrator only."""

    must_change_password = models.BooleanField(
        "Мора да ја смени лозинката",
        default=True,
        help_text="Корисникот мора да постави нова лозинка при следната најава.",
    )

    smena = models.ForeignKey(
        "smeni.Smena",
        verbose_name="смена (за командир на смена)",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="+",
        help_text="Командирот на смена ги гледа часовите, отсуствата и основот за боледување само за оваа смена.",
    )

    class Meta:
        verbose_name = "корисник"
        verbose_name_plural = "корисници"

    def __str__(self):
        full = self.get_full_name()
        return f"{full} ({self.username})" if full else self.username

    @property
    def role_names(self):
        return [g.name for g in self.groups.all()]
