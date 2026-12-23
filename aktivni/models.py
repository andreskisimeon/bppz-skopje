from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.utils import timezone

from codebooks.models import Opstina

# Wide box around the City of Skopje and its 17 municipalities: a point outside it is a mis-click.
LAT_MIN, LAT_MAX, LNG_MIN, LNG_MAX = 41.75, 42.25, 21.05, 21.85


class AktivenPozar(models.Model):
    """A fire in progress, shown on the map until it is extinguished (and 24 hours after)."""

    class Vid(models.TextChoices):
        OBJEKT = "objekt", "Објект"
        VOZILO = "vozilo", "Возило"
        OTVOREN = "otvoren", "Отворен простор"
        DRUGO = "drugo", "Друго"

    class Status(models.TextChoices):
        AKTIVEN = "aktiven", "Активен"
        LOKALIZIRAN = "lokaliziran", "Локализиран"
        LIKVIDIRAN = "likvidiran", "Ликвидиран"

    opis = models.TextField("опис")
    vid = models.CharField("вид", max_length=10, choices=Vid.choices, default=Vid.OBJEKT)
    adresa = models.CharField("адреса / локација", max_length=255, blank=True)
    opstina = models.ForeignKey(Opstina, verbose_name="општина", on_delete=models.PROTECT, null=True, blank=True,
                                related_name="+")
    lat = models.DecimalField("географска ширина", max_digits=8, decimal_places=6)
    lng = models.DecimalField("географска должина", max_digits=8, decimal_places=6)

    prijaven = models.DateTimeField("пријавен", default=timezone.now)
    lokaliziran = models.DateTimeField("локализиран", null=True, blank=True)
    likvidiran = models.DateTimeField("ликвидиран", null=True, blank=True)

    smena = models.ForeignKey("smeni.Smena", verbose_name="смена", on_delete=models.SET_NULL, null=True, blank=True,
                              related_name="+")
    pozarnikari = models.PositiveSmallIntegerField("пожарникари", null=True, blank=True)
    vozila = models.TextField("возила", blank=True, help_text="Едно возило во ред.")
    rakovodi = models.CharField("раководи", max_length=120, blank=True)

    p1 = models.ForeignKey("p1.Pozar", verbose_name="лист П-1", on_delete=models.SET_NULL, null=True, blank=True,
                           related_name="aktivni_pozari")
    p2 = models.ForeignKey("p2.Pozar2", verbose_name="лист П-2", on_delete=models.SET_NULL, null=True, blank=True,
                           related_name="aktivni_pozari")

    telegram = models.CharField("Telegram", max_length=255, blank=True, editable=False,
                                help_text="Дали е испратен во Telegram групата на смената (aktivni/telegram.py).")
    telegram_pocetok = models.DateTimeField("последно праќање во Telegram", null=True, blank=True, editable=False)

    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="внесил", on_delete=models.PROTECT,
                                   null=True, blank=True, related_name="+")
    created_at = models.DateTimeField("внесено", auto_now_add=True)
    updated_at = models.DateTimeField("изменето", auto_now=True)

    class Meta:
        verbose_name = "активен пожар"
        verbose_name_plural = "активни пожари"
        ordering = ["-prijaven", "-id"]
        constraints = [
            models.CheckConstraint(condition=Q(lat__gte=LAT_MIN, lat__lte=LAT_MAX, lng__gte=LNG_MIN, lng__lte=LNG_MAX),
                                   name="aktiven_vo_skopje"),
            models.CheckConstraint(condition=Q(lokaliziran__isnull=True) | Q(lokaliziran__gte=F("prijaven")),
                                   name="aktiven_lokaliziran_po_prijava"),
            models.CheckConstraint(condition=Q(likvidiran__isnull=True) | Q(likvidiran__gte=F("prijaven")),
                                   name="aktiven_likvidiran_po_prijava"),
            models.CheckConstraint(condition=Q(lokaliziran__isnull=True) | Q(likvidiran__isnull=True)
                                   | Q(likvidiran__gte=F("lokaliziran")), name="aktiven_likvidiran_po_lokaliziran"),
        ]
        indexes = [models.Index(fields=["likvidiran"])]

    def __str__(self):
        where = self.adresa or (self.opstina.naziv if self.opstina_id else "")
        return f"Пожар {timezone.localtime(self.prijaven):%d.%m.%Y %H:%M}" + (f", {where}" if where else "")

    @property
    def status(self):
        if self.likvidiran:
            return self.Status.LIKVIDIRAN
        if self.lokaliziran:
            return self.Status.LOKALIZIRAN
        return self.Status.AKTIVEN

    def get_status_display(self):
        return self.Status(self.status).label

    @property
    def vozila_list(self):
        """Vehicle names, one per line in the form (commas also accepted)."""
        return [v.strip() for line in self.vozila.splitlines() for v in line.split(",") if v.strip()]

    @property
    def sheet_app(self):
        """Which sheet this fire is reported on: open-space fires on П-2, everything else on П-1."""
        return "p2" if self.vid == self.Vid.OTVOREN else "p1"

    @property
    def sheet(self):
        return self.p2 if self.sheet_app == "p2" else self.p1

    @classmethod
    def on_map(cls, now=None):
        """Not yet extinguished, or extinguished in the last 24 hours."""
        now = now or timezone.now()
        return cls.objects.filter(Q(likvidiran__isnull=True) | Q(likvidiran__gte=now - timezone.timedelta(hours=24)))

    @classmethod
    def active_count(cls):
        return cls.objects.filter(likvidiran__isnull=True).count()
