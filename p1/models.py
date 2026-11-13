"""
Статистички лист за пожар П-1 (за објекти): one row = one paper sheet.

Mirrors the Access table tbl_Pozar field for field (same table name, codes and
validation rules), with real database constraints instead of Access field rules.
"""

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q

from codebooks import models as cb

YEAR_MIN, YEAR_MAX = 1990, 2100

# Paper section 7, in the order the times must follow.
TIME_ORDER = [
    "prijava_primena",
    "dojdeno_na_mesto",
    "pozar_lokaliziran",
    "pozar_likvidiran",
    "intervencija_zavrsena",
]

TIME_ORDER_MESSAGE = (
    "Времињата во дел 7 мора да одат по ред: пријава <= доаѓање <= локализиран <= "
    "ликвидиран <= завршена интервенција."
)

NON_NEGATIVE = [
    "oddalecenost_km",
    "ostanato_kolicina",
    "povrsina_pred_doagjanje_m2",
    "mlazovi_voda",
    "mlazovi_pena",
    "sirenje_vo_sektor_m2",
    "prosiren_nov_sektor_m2",
    "materijalna_steta_den",
    "poginati_pozarnikari",
    "poginati_ostanati",
    "povredeni_pozarnikari",
    "povredeni_ostanati",
    "opozarena_povrsina_m2",
    "voda_l",
    "penilo_l",
    "prasok_kg",
    "co2_kg",
]


def code(model, label, column):
    """Foreign key to a codebook. PROTECT: a code that is used on a sheet cannot be deleted."""
    return models.ForeignKey(
        model,
        verbose_name=label,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        db_column=column,
        related_name="+",
    )


def amount(label, digits=12):
    return models.DecimalField(
        label, max_digits=digits, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0, "Вредноста не може да биде негативна.")],
    )


def count(label):
    return models.PositiveIntegerField(
        label, null=True, blank=True, validators=[MinValueValidator(0, "Вредноста не може да биде негативна.")]
    )


def moment(label):
    return models.DateTimeField(label, null=True, blank=True)


class Pozar(models.Model):
    reden_broj = models.PositiveIntegerField("реден број на листот", validators=[MinValueValidator(1)])
    godina = models.PositiveSmallIntegerField(
        "година", validators=[MinValueValidator(YEAR_MIN), MaxValueValidator(YEAR_MAX)]
    )

    # 1. Место на пожарот
    ulica_broj = models.CharField("улица и број", max_length=255, blank=True)
    opstina = code(cb.Opstina, "општина", "opstinasifra")
    oddalecenost_km = amount("оддалеченост од ТППЕ (км)", 8)
    # 2. Оштетен
    osteten_ime = models.CharField("име", max_length=255, blank=True)
    granka_dejnost_sifra = models.CharField("гранка на дејност – шифра", max_length=10, blank=True)
    granka_dejnost_opis = models.CharField("гранка на дејност – опис", max_length=255, blank=True)
    # 3. Сопственост и осигуреност
    sopstvenost = code(cb.Sopstvenost, "сопственост", "sopstvenostsifra")
    osiguranost = code(cb.Osiguranost, "осигуреност", "osiguranostsifra")
    # 4. Објектот каде е настанат пожарот
    gradezen_objekt = code(cb.GradezenObjekt, "Iа градежен објект", "gradezenobjektsifra")
    polozba = code(cb.PolozbaProstorii, "Iб положба на просториите", "polozbasifra")
    stepen_ostetuvanje = code(cb.StepenOstetuvanje, "Iв степен на оштетување", "stepenostetuvanjesifra")
    soobrakjajno_sredstvo = code(cb.SoobrakjajnoSredstvo, "II сообраќајно средство", "soobrakjajnosredstvosifra")
    ostanato = code(cb.Ostanato, "III останато", "ostanatosifra")
    ostanato_kolicina = amount("III количина (тони / m³)")
    ostanato_opis = models.CharField("III друго – опис", max_length=255, blank=True)
    # 5., 6.
    predizvikan = code(cb.Predizvikan, "пожарот е предизвикан", "predizvikansifra")
    pricina = code(cb.Pricina, "причина за пожарот", "pricinasifra")
    # 7. Време
    pozar_nastanal = moment("пожарот настанал")
    vo_rabotno_vreme = code(cb.DaNe, "во работно време", "vorabotnovremesifra")
    prijava_primena = moment("пријавата е примена")
    dojdeno_na_mesto = moment("дојдено е на местото")
    pozar_lokaliziran = moment("пожарот е локализиран")
    pozar_likvidiran = moment("пожарот е ликвидиран")
    intervencija_zavrsena = moment("интервенцијата е завршена")
    # 8., 9.
    otkrien = code(cb.Otkrien, "пожарот е откриен", "otkriensifra")
    izvestena = code(cb.Izvestena, "ТПП е известена", "izvestenasifra")
    # 10. Тактички настап
    povrsina_pred_doagjanje_m2 = amount("опожарена површина до доаѓањето (m²)")
    klasa = code(cb.KlasaPozar, "класа на пожарот", "klasasifra")
    takticki_zafat = code(cb.TaktickiZafat, "I тактички зафати", "taktickizafatsifra")
    nivo_gasnenje = code(cb.NivoGasnenje, "II ниво на гаснење", "nivogasnenjesifra")
    mlazovi_voda = count("III млазови вода")
    mlazovi_pena = count("III млазови пена")
    broj_strani = code(cb.BrojStrani, "IV од колку страни е гаснет", "brojstranisifra")
    sirenje_vo_sektor = code(cb.DaNe, "V се ширел во затекнатиот сектор", "sirenjevosektorsifra")
    sirenje_vo_sektor_m2 = amount("V зафатил (m²)")
    prosiren_nov_sektor = code(cb.DaNe, "VI се проширил на неопожарен сектор", "prosirennovsektorsifra")
    prosiren_nov_sektor_m2 = amount("VI зафатил (m²)")
    teskotii = models.ManyToManyField(
        cb.Teskotija, verbose_name="VII тешкотии при интервенцијата", blank=True, through="PozarTeskotija"
    )
    # 12. Последици
    materijalna_steta_den = amount("проценета материјална штета (денари)", 15)
    poginati_pozarnikari = count("погинати – пожарникари")
    poginati_ostanati = count("погинати – останати")
    povredeni_pozarnikari = count("повредени – пожарникари")
    povredeni_ostanati = count("повредени – останати")
    opozarena_povrsina_m2 = amount("опожарена површина (m²)")
    # 13. Потрошени средства
    voda_l = amount("вода (литри)")
    penilo_l = amount("пенило (литри)")
    prasok_kg = amount("прашак (кгр)")
    co2_kg = amount("CO₂ (кгр)")
    ostetena_oprema = models.TextField("оштетена опрема", blank=True)
    # 14., 15.
    tppe_ne_ucestvuvala = code(cb.NeUcestvuvala, "ТППЕ не учествувала", "tppeneucestvuvalasifra")
    podneseni_prijavi = code(cb.PodneseniPrijavi, "поднесени пријави", "podneseniprijavisifra")
    # Потпис
    datum_na_listot = models.DateField("дата (на листот)", null=True, blank=True)
    komandir_na_ceta = models.CharField("командир на чета", max_length=120, blank=True)
    komandant = models.CharField("командант", max_length=120, blank=True)
    napomena = models.TextField("забелешка", blank=True)

    # Replaces VnesenOd / VnesenoNa.
    created_at = models.DateTimeField("внесено на", auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="внесено од", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    updated_at = models.DateTimeField("последна измена", auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="изменето од", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "tbl_pozar"
        verbose_name = "лист П-1"
        verbose_name_plural = "листови П-1"
        ordering = ["-godina", "-reden_broj"]
        permissions = [("print_pozar", "Може да печати лист П-1")]
        constraints = [
            models.UniqueConstraint(
                fields=["godina", "reden_broj"],
                name="p1_unique_godina_broj",
                violation_error_message="Веќе постои лист П-1 со овој реден број за таа година.",
            ),
            models.CheckConstraint(
                condition=Q(godina__gte=YEAR_MIN, godina__lte=YEAR_MAX),
                name="p1_godina_range",
                violation_error_message="Годината мора да е помеѓу 1990 и 2100.",
            ),
            models.CheckConstraint(condition=Q(reden_broj__gte=1), name="p1_reden_broj_positive"),
            *[
                models.CheckConstraint(
                    condition=Q(**{f"{f}__isnull": True}) | Q(**{f"{f}__gte": 0}),
                    name=f"p1_{f}_nonneg",
                    violation_error_message="Вредноста не може да биде негативна.",
                )
                for f in NON_NEGATIVE
            ],
            *[
                models.CheckConstraint(
                    condition=Q(**{f"{a}__isnull": True}) | Q(**{f"{b}__isnull": True}) | Q(**{f"{b}__gte": F(a)}),
                    name=f"p1_time_{a}_le_{b}",
                    violation_error_message=TIME_ORDER_MESSAGE,
                )
                for a, b in zip(TIME_ORDER, TIME_ORDER[1:])
            ],
            models.CheckConstraint(
                condition=Q(pozar_nastanal__isnull=True)
                | Q(prijava_primena__isnull=True)
                | Q(prijava_primena__gte=F("pozar_nastanal")),
                name="p1_time_nastanal_le_prijava",
                violation_error_message="Пожарот не може да настане по примената пријава (дел 7).",
            ),
        ]
        indexes = [
            models.Index(fields=["pozar_nastanal"]),
        ]

    def __str__(self):
        return f"П-1 бр. {self.reden_broj}/{self.godina}"

    @property
    def broj(self):
        return f"{self.reden_broj}/{self.godina}"

    @classmethod
    def next_number(cls, godina):
        last = cls.objects.filter(godina=godina).aggregate(m=models.Max("reden_broj"))["m"]
        return (last or 0) + 1

    def create_participant_rows(self):
        """One row per participant type, as printed in section 11 of the paper form."""
        existing = set(self.ucesnici.values_list("tip_ucesnik_id", flat=True))
        for tip in cb.TipUcesnik.objects.exclude(sifra__in=existing).order_by("sifra"):
            PozarUcesnik.objects.create(pozar=self, tip_ucesnik=tip)

    # Fields the 19 statistics reports group or calculate by (statistika/reports.py).
    # (label, tab on the form, "is missing" as a query, "is missing" for one sheet)
    STAT_CHECKS = [
        ("Општина", "t1", Q(opstina__isnull=True), lambda s: s.opstina_id is None),
        ("Објект, возило или друго (4)", "t2",
         Q(gradezen_objekt__isnull=True, soobrakjajno_sredstvo__isnull=True, ostanato__isnull=True),
         lambda s: s.gradezen_objekt_id is None and s.soobrakjajno_sredstvo_id is None and s.ostanato_id is None),
        ("Причина (6)", "t2", Q(pricina__isnull=True), lambda s: s.pricina_id is None),
        ("Пожарот настанал (7)", "t3", Q(pozar_nastanal__isnull=True), lambda s: s.pozar_nastanal is None),
        ("Пријавата е примена (7)", "t3", Q(prijava_primena__isnull=True), lambda s: s.prijava_primena is None),
        ("Дојдено на местото (7)", "t3", Q(dojdeno_na_mesto__isnull=True), lambda s: s.dojdeno_na_mesto is None),
    ]

    def missing_for_stats(self):
        """[(label, tab)] of the fields the statistics need that are still empty."""
        return [(label, tab) for label, tab, _, empty in self.STAT_CHECKS if empty(self)]

    @classmethod
    def incomplete_q(cls):
        q = Q(pk__in=[])
        for _, _, missing, _ in cls.STAT_CHECKS:
            q |= missing
        return q

    @property
    def odziv_minuti(self):
        """Response time in minutes (report received -> arrived on site)."""
        if self.prijava_primena and self.dojdeno_na_mesto:
            return round((self.dojdeno_na_mesto - self.prijava_primena).total_seconds() / 60)
        return None


class PozarUcesnik(models.Model):
    """11. Учесници во интервенцијата: fixed rows, one per participant type."""

    pozar = models.ForeignKey(Pozar, on_delete=models.CASCADE, related_name="ucesnici", db_column="pozarid")
    tip_ucesnik = models.ForeignKey(
        cb.TipUcesnik, verbose_name="учесници", on_delete=models.PROTECT, db_column="tipucesniksifra", related_name="+"
    )
    broj_pp_vozila = count("број на ПП возила")
    broj_ucesnici = count("број на учесници")
    broj_rabotni_casovi = amount("број на работни часови", 10)

    class Meta:
        db_table = "tbl_pozarucesnik"
        verbose_name = "учесник во интервенција"
        verbose_name_plural = "учесници во интервенција"
        ordering = ["pozar", "tip_ucesnik"]
        constraints = [
            models.UniqueConstraint(fields=["pozar", "tip_ucesnik"], name="p1_ucesnik_once_per_sheet"),
            models.CheckConstraint(
                condition=Q(broj_rabotni_casovi__isnull=True) | Q(broj_rabotni_casovi__gte=0),
                name="p1_ucesnik_casovi_nonneg",
            ),
        ]

    def __str__(self):
        return f"{self.pozar} – {self.tip_ucesnik.naziv}"

    @property
    def is_empty(self):
        return not (self.broj_pp_vozila or self.broj_ucesnici or self.broj_rabotni_casovi)


class PozarTeskotija(models.Model):
    """10.VII Тешкотии при интервенцијата (several per sheet)."""

    pozar = models.ForeignKey(Pozar, on_delete=models.CASCADE, db_column="pozarid")
    teskotija = models.ForeignKey(cb.Teskotija, on_delete=models.PROTECT, db_column="teskotijasifra", related_name="+")

    class Meta:
        db_table = "tbl_pozarteskotija"
        constraints = [models.UniqueConstraint(fields=["pozar", "teskotija"], name="p1_teskotija_once_per_sheet")]

    def __str__(self):
        return f"{self.pozar} – {self.teskotija.naziv}"
