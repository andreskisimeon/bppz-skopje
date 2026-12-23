"""
Shift schedule (распоред на смени) and working hours: replaces the commander's
AI Studio demo. Same rules as the demo:

- 4 shifts in a 4-day cycle: day 07:00–19:00 (12 h), night 19:00–07:00 (12 h, of
  which 8 h are statutory night hours 22:00–06:00), then 24 h and 48 h off.
- The cycle is fixed by an anchor date (demo: 2027-01-01, shift 1 on day duty).
- Hours are the commander's app's (brigade decision 17.11.2026, smeni/raspored.py): all 12 h of a shift count on
  the date it starts, also for Sundays and holidays.
- Holidays: state holidays for everyone, religious ones by the employee's religion, community ones by nationality.
- Absences ГО / Б / ПО: 8 h per weekday (Mon–Fri, holidays included) and the shift that day is not worked.
"""

import calendar

from django.conf import settings
from django.contrib.postgres.constraints import ExclusionConstraint
from django.contrib.postgres.fields import DateRangeField, RangeOperators
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import F, Func, Q


def visible_shifts(user):
    """Shift numbers whose hours, staff and absences this user may see."""
    if user.has_perm("smeni.view_site_smeni"):
        return [1, 2, 3, 4]
    return [user.smena_id] if getattr(user, "smena_id", None) else []


def can_see_sick_note(user, otsustvo):
    return user.has_perm("smeni.view_bolovanje_detali") and otsustvo.vraboten.smena_id in visible_shifts(user)


class Smena(models.Model):
    """One of the 4 shifts."""

    broj = models.PositiveSmallIntegerField("смена", primary_key=True)
    naziv = models.CharField("назив", max_length=60)
    komandir = models.ForeignKey(
        "Vraboten", verbose_name="командир на смена", on_delete=models.SET_NULL, null=True, blank=True, related_name="+"
    )
    telegram_chat_id = models.CharField(
        "Telegram група (chat id)", max_length=32, blank=True,
        help_text="Групата на смената каде ботот ги праќа новите пожари. Се наоѓа со: bppz-telegram groups",
    )

    class Meta:
        verbose_name = "смена"
        verbose_name_plural = "смени"
        ordering = ["broj"]
        constraints = [models.CheckConstraint(condition=Q(broj__gte=1, broj__lte=4), name="smena_1_4")]
        permissions = [
            ("view_raspored", "Може да го гледа распоредот на смени"),
            ("view_casovi", "Може да ги гледа пресметките на часови"),
            ("view_site_smeni", "Ги гледа сите смени (без ова: само својата смена)"),
        ]

    def __str__(self):
        return self.naziv or f"Смена {self.broj}"


class Postavki(models.Model):
    """Single row: where the 4-day cycle starts."""

    anchor = models.DateField(
        "почетен датум на циклусот", help_text="Датум кога смена 1 е денска (во демото на командантот: 01.01.2027)."
    )

    class Meta:
        verbose_name = "поставка на распоредот"
        verbose_name_plural = "поставки на распоредот"

    def __str__(self):
        return f"Циклус од {self.anchor:%d.%m.%Y}"

    @classmethod
    def current(cls):
        obj = cls.objects.order_by("pk").first()
        if obj is None:
            from datetime import date

            obj = cls.objects.create(anchor=date(2027, 1, 1))
        return obj


RELIGIONS = [("Православна", "Православна"), ("Исламска", "Исламска"), ("Католичка", "Католичка"), ("Друга", "Друга")]
NATIONALITIES = [(n, n) for n in ["Македонец", "Албанец", "Турчин", "Ром", "Србин", "Влав", "Бошњак", "Друга"]]


class Vraboten(models.Model):
    # Optional: the staff list from HR has no badge numbers yet (people are matched by name, smeni/staff_import.py).
    sluzben_broj = models.CharField("службен број", max_length=20, unique=True, null=True, blank=True)
    ime = models.CharField("име", max_length=60)
    prezime = models.CharField("презиме", max_length=60)
    smena = models.ForeignKey(Smena, verbose_name="смена", on_delete=models.PROTECT, related_name="vraboteni",
                              null=True, blank=True, help_text="Празно = не работи во смени (нема распоред и часови).")
    rabotno_mesto = models.CharField("работно место", max_length=120, blank=True)
    stanica = models.CharField("противпожарна станица", max_length=120, blank=True)
    telefon = models.CharField("телефон", max_length=30, blank=True)
    veroispoved = models.CharField(
        "вероисповед", max_length=20, choices=RELIGIONS, default="Православна",
        help_text="Само за верските празници што му следуваат (Закон за празници).",
    )
    nacionalnost = models.CharField(
        "заедница", max_length=20, choices=NATIONALITIES, default="Македонец",
        help_text="Само за празниците на заедницата што му следуваат.",
    )
    aktiven = models.BooleanField("активен", default=True)
    redosled = models.PositiveSmallIntegerField("редослед во смената", default=0)

    class Meta:
        verbose_name = "вработен"
        verbose_name_plural = "вработени"
        ordering = ["smena", "redosled", "prezime", "ime"]
        # Community and religion are special-category personal data: listed only for those with this permission.
        permissions = [("view_licni_podatoci", "Ги гледа заедницата и вероисповедта на вработените")]

    def __str__(self):
        return f"{self.ime} {self.prezime}" + (f" ({self.sluzben_broj})" if self.sluzben_broj else "")

    @property
    def polno_ime(self):
        return f"{self.ime} {self.prezime}"


class VoSmena(models.Model):
    """From date `od` the employee is in shift `smena`, so past months keep the shift they had then.
    No rows = always in Vraboten.smena. The first change also stores the old shift from OD_POCETOK."""

    vraboten = models.ForeignKey(Vraboten, verbose_name="вработен", on_delete=models.CASCADE, related_name="smeni_od")
    smena = models.ForeignKey(Smena, verbose_name="смена", on_delete=models.PROTECT, related_name="+",
                              null=True, blank=True)  # empty = no shift from that date
    od = models.DateField("во смената од")

    class Meta:
        verbose_name = "смена на вработен од датум"
        verbose_name_plural = "смени на вработени по датум"
        ordering = ["vraboten", "od"]
        constraints = [models.UniqueConstraint(fields=["vraboten", "od"], name="vo_smena_eden_datum")]

    def __str__(self):
        return f"{self.vraboten.polno_ime}: смена {self.smena_id} од {self.od:%d.%m.%Y}"


class Praznik(models.Model):
    class Vid(models.TextChoices):
        DRZAVEN = "state", "државен (за сите)"
        VERSKI = "religious", "верски"
        ZAEDNICA = "nationality", "на заедница"

    naziv = models.CharField("назив", max_length=120)
    mesec = models.PositiveSmallIntegerField("месец")
    den = models.PositiveSmallIntegerField("ден")
    godina = models.PositiveSmallIntegerField(
        "година", null=True, blank=True, help_text="Празно = секоја година (фиксен датум). Подвижни празници имаат година."
    )
    vid = models.CharField("вид", max_length=20, choices=Vid.choices, default=Vid.DRZAVEN)
    veroispoved = models.CharField("за вероисповед", max_length=20, choices=RELIGIONS, blank=True)
    nacionalnost = models.CharField("за заедница", max_length=20, choices=NATIONALITIES, blank=True)
    opis = models.CharField("опис", max_length=200, blank=True)

    class Meta:
        verbose_name = "празник"
        verbose_name_plural = "празници"
        ordering = ["mesec", "den", "godina"]
        constraints = [
            models.CheckConstraint(condition=Q(mesec__gte=1, mesec__lte=12, den__gte=1, den__lte=31), name="praznik_datum"),
            models.CheckConstraint(
                condition=Q(vid="state") | Q(vid="religious", veroispoved__gt="") | Q(vid="nationality", nacionalnost__gt=""),
                name="praznik_target",
                violation_error_message="Верски празник бара вероисповед, празник на заедница бара заедница.",
            ),
        ]

    def __str__(self):
        when = f"{self.den:02d}.{self.mesec:02d}." + (f"{self.godina}" if self.godina else " (секоја година)")
        return f"{when} {self.naziv}"

    def clean(self):
        # 31.04 or 30.02 would be saved and then silently never count as a holiday.
        if self.mesec and self.den and 1 <= self.mesec <= 12:
            if not 1 <= self.den <= calendar.monthrange(self.godina or 2028, self.mesec)[1]:  # 2028: a leap year
                raise ValidationError({"den": "Тој месец нема таков ден."})

    def applies_to(self, employee):
        if self.vid == self.Vid.DRZAVEN:
            return True
        if self.vid == self.Vid.VERSKI:
            return self.veroispoved == employee.veroispoved
        return self.nacionalnost == employee.nacionalnost


class Otsustvo(models.Model):
    class Vid(models.TextChoices):
        GO = "GO", "Годишен одмор (ГО)"
        BOLEDUVANJE = "B", "Боледување (Б)"
        PLATENO = "PO", "Платено отсуство (ПО)"

    KRATKO = {"GO": "ГО", "B": "Б", "PO": "ПО"}

    vraboten = models.ForeignKey(Vraboten, verbose_name="вработен", on_delete=models.PROTECT, related_name="otsustva")
    vid = models.CharField("вид", max_length=2, choices=Vid.choices)
    od = models.DateField("од")
    do = models.DateField("до (вклучително)")
    zabeleska = models.CharField(
        "основ / забелешка", max_length=255, blank=True,
        help_text="На пр. број на решение. Кај боледување ја гледаат само овластени лица.",
    )
    created_at = models.DateTimeField("внесено на", auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="внесено од", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "отсуство"
        verbose_name_plural = "отсуства"
        ordering = ["-od"]
        permissions = [("view_bolovanje_detali", "Може да ја гледа забелешката (основот) кај боледување")]
        constraints = [
            models.CheckConstraint(condition=Q(do__gte=F("od")), name="otsustvo_do_ge_od",
                                   violation_error_message="Датумот „до“ не може да е пред „од“."),
            ExclusionConstraint(
                name="otsustvo_no_overlap",
                expressions=[
                    (F("vraboten"), RangeOperators.EQUAL),
                    (Func(F("od"), F("do"), models.Value("[]"), function="daterange", output_field=DateRangeField()),
                     RangeOperators.OVERLAPS),
                ],
                violation_error_message="Вработениот веќе има отсуство во овој период.",
            ),
        ]

    def __str__(self):
        return f"{self.kratko} {self.vraboten.polno_ime} {self.od:%d.%m.%Y}–{self.do:%d.%m.%Y}"

    @property
    def kratko(self):
        return self.KRATKO[self.vid]


class IzmenaDen(models.Model):
    """What an employee worked on one day when it differs from the schedule (a swap, an extra shift, a day off).
    Leave on a day is an Otsustvo instead, so a day has either a change here or an absence, never both."""

    class Vid(models.TextChoices):
        DENSKA = "D", "Денска 07–19"
        NOKNA = "N", "Ноќна 19–07"
        SLOBODEN = "OFF", "Слободен"

    vraboten = models.ForeignKey(Vraboten, verbose_name="вработен", on_delete=models.CASCADE, related_name="izmeni")
    datum = models.DateField("датум")
    vid = models.CharField("смена тој ден", max_length=3, choices=Vid.choices)
    created_at = models.DateTimeField("внесено на", auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="внесено од", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "измена на ден"
        verbose_name_plural = "измени на денови"
        ordering = ["datum"]
        constraints = [models.UniqueConstraint(fields=["vraboten", "datum"], name="izmena_eden_den")]

    def __str__(self):
        return f"{self.vraboten.polno_ime} {self.datum:%d.%m.%Y}: {self.get_vid_display()}"


class Zamena(models.Model):
    """Two firefighters swap: for one date (each works the other's shift that day, as day changes) or for good
    (their shifts are exchanged, as \"Замени смена\" in the commander's app)."""

    class Vid(models.TextChoices):
        DEN = "den", "За еден ден"
        TRAJNA = "trajna", "Трајна (ги заменува смените)"

    prv = models.ForeignKey(Vraboten, verbose_name="прв вработен (кој бара замена)", on_delete=models.CASCADE,
                            related_name="zameni_prv")
    vtor = models.ForeignKey(Vraboten, verbose_name="втор вработен", on_delete=models.CASCADE, related_name="zameni_vtor")
    vid = models.CharField("вид", max_length=6, choices=Vid.choices, default=Vid.DEN)
    datum = models.DateField("датум", help_text="За еден ден: денот на замената. Трајна: од кога важи.")
    pricina = models.CharField("причина за замената", max_length=255, default="Лични причини / договор меѓу работниците")
    smena_prv = models.PositiveSmallIntegerField("смена на првиот пред замената", null=True, blank=True)
    smena_vtor = models.PositiveSmallIntegerField("смена на вториот пред замената", null=True, blank=True)
    created_at = models.DateTimeField("внесено на", auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="внесено од", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        verbose_name = "замена на смена"
        verbose_name_plural = "замени на смени"
        ordering = ["-datum", "-id"]
        constraints = [models.CheckConstraint(condition=~Q(prv=F("vtor")), name="zamena_dvajca")]

    def __str__(self):
        return f"Замена {self.prv.polno_ime} ↔ {self.vtor.polno_ime} ({self.get_vid_display().lower()}, {self.datum:%d.%m.%Y})"
