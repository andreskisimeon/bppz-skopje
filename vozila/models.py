"""
The brigade's vehicles and their log: when each one left the station and when it came back.

The working hours of a vehicle are the time between leaving and returning. As with the shifts (all hours of a shift
count on the day it starts), a whole trip counts in the month in which the vehicle left.
"""

from datetime import timedelta, timezone as dt_timezone

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateTimeRangeField, RangeOperators
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Func, Q
from django.db.models.functions import Lower
from django.utils import timezone

NEG = "Вредноста не може да биде негативна."
LONG = timedelta(hours=24)  # a longer trip is shown as "проверете": usually a return that was entered late or wrong
MAX_TRIP = timedelta(days=31)


def same_name(text):
    """How names are compared: "стара  3ТА" typed on a fire is the vehicle "Стара 3та"."""
    return " ".join(text.split()).casefold()


class Vozilo(models.Model):
    ime = models.CharField("име", max_length=80, help_text="Како што го викате, на пр. Стара 3та.")
    registracija = models.CharField("регистрација", max_length=20, blank=True)
    tip = models.CharField("вид", max_length=80, blank=True, help_text="На пр. цистерна, автоскала, комбе.")
    aktivno = models.BooleanField("во употреба", default=True)
    zabeleska = models.CharField("забелешка", max_length=255, blank=True)

    class Meta:
        verbose_name = "возило"
        verbose_name_plural = "возила"
        ordering = ["-aktivno", "ime"]
        constraints = [
            models.UniqueConstraint(Lower("ime"), name="vozilo_ime_unique",
                                    violation_error_message="Веќе постои возило со ова име."),
        ]

    def __str__(self):
        return self.ime

    def save(self, *args, **kwargs):
        self.ime = " ".join(self.ime.split())
        super().save(*args, **kwargs)


class Izlez(models.Model):
    """One trip of one vehicle. Without `vrati` the vehicle is still out."""

    class Namena(models.TextChoices):
        POZAR = "pozar", "Пожар"
        TEHNICKA = "tehnicka", "Техничка интервенција"
        OBEZBEDUVANJE = "obezbeduvanje", "Обезбедување"
        VEZBA = "vezba", "Вежба"
        SERVIS = "servis", "Сервис / гориво"
        DRUGO = "drugo", "Друго"

    vozilo = models.ForeignKey(Vozilo, verbose_name="возило", on_delete=models.PROTECT, related_name="izlezi")
    trgna = models.DateTimeField("тргна")
    vrati = models.DateTimeField("се врати", null=True, blank=True)
    namena = models.CharField("намена", max_length=15, choices=Namena.choices, default=Namena.POZAR)
    pozar = models.ForeignKey("aktivni.AktivenPozar", verbose_name="пожар", on_delete=models.SET_NULL, null=True,
                              blank=True, related_name="izlezi")
    smena = models.ForeignKey("smeni.Smena", verbose_name="смена", on_delete=models.SET_NULL, null=True, blank=True,
                              related_name="+")
    vozac = models.CharField("возач", max_length=120, blank=True)
    km_pocetok = models.PositiveIntegerField("километри на тргнување", null=True, blank=True)
    km_kraj = models.PositiveIntegerField("километри на враќање", null=True, blank=True)
    motocasovi = models.DecimalField(
        "моточасови (пумпа)", max_digits=6, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0, NEG), MaxValueValidator(999, "Проверете ги моточасовите.")])
    zabeleska = models.CharField("забелешка", max_length=255, blank=True)

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="внесил", on_delete=models.PROTECT,
                                   null=True, blank=True, related_name="+")
    created_at = models.DateTimeField("внесено", auto_now_add=True)
    updated_at = models.DateTimeField("изменето", auto_now=True)

    class Meta:
        verbose_name = "излез на возило"
        verbose_name_plural = "излези на возила"
        ordering = ["-trgna", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(vrati__isnull=True) | Q(vrati__gte=F("trgna")), name="izlez_vrati_po_trgna",
                                   violation_error_message="Не може да се врати пред да тргне."),
            models.CheckConstraint(condition=Q(km_pocetok__isnull=True) | Q(km_kraj__isnull=True)
                                   | Q(km_kraj__gte=F("km_pocetok")), name="izlez_km_po_red",
                                   violation_error_message="Километрите на враќање се помали од оние на тргнување."),
            ExclusionConstraint(
                name="izlez_bez_preklop",
                expressions=[
                    (F("vozilo"), RangeOperators.EQUAL),
                    (Func(F("trgna"), F("vrati"), models.Value("[)"), function="tstzrange",
                          output_field=DateTimeRangeField()), RangeOperators.OVERLAPS),
                ],
                violation_error_message="Излезот се преклопува со друг излез на ова возило. Внесете кога се вратило (на "
                                        "овој или на претходниот излез).",
            ),
        ]
        indexes = [models.Index(fields=["trgna"])]

    def __str__(self):
        return f"{self.vozilo.ime}, {timezone.localtime(self.trgna):%d.%m.%Y %H:%M}"

    @property
    def traenje(self):
        """Time out of the station, None while the vehicle is out. In UTC: local times lie on the clock-change days."""
        if self.vrati is None:
            return None
        return self.vrati.astimezone(dt_timezone.utc) - self.trgna.astimezone(dt_timezone.utc)

    @property
    def km(self):
        if self.km_pocetok is None or self.km_kraj is None:
            return None
        return self.km_kraj - self.km_pocetok

    @property
    def proveri(self):
        """Out, or was out, for more than 24 hours: usually the return was not entered."""
        end = self.vrati or timezone.now()
        return end - self.trgna > LONG
