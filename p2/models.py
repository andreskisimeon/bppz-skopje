"""
Статистички лист за пожар П-2 (за отворени простори): one row = one paper sheet,
plus the six fixed-row tables of the paper form (7.1, 7.2, 9.3, 10.1, 10.2.3, 10.2.4).

Mirrors the Access tables tbl_Pozar2* (same names, codes and rules). Totals
("вкупно") are never stored: print and statistics add up the rows.
"""

from itertools import product

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q, Sum

from codebooks import models as cb
from p1.models import YEAR_MAX, YEAR_MIN, amount, code, count, moment

NEG = "Вредноста не може да биде негативна."

# Paper section 2, in the order the times must follow (Access: 2.3 <= 2.4 <= 2.5 <= 2.6;
# 2.1 <= 2.2 <= 2.3 added here, as on P-1).
TIME_ORDER = [
    "vreme_nastanuvanje",
    "vreme_otkrivanje",
    "vreme_prijavuvanje",
    "vreme_pristignuvanje",
    "vreme_lokaliziranje",
    "vreme_likvidiranje",
]
TIME_ORDER_MESSAGE = (
    "Дел 2: времињата мора да одат по ред (настанување <= откривање <= пријавување <= "
    "пристигнување <= локализирање <= ликвидирање)."
)

# Aircraft and helicopters in lkp_P2_Vozilo: the only rows that may have drops.
AIRCRAFT = (6, 7)
DROPS_MESSAGE = "Бројот на исфрлувања се внесува само за авиони и хеликоптери."


def ranged(label, low, high, message, model_field=models.PositiveSmallIntegerField):
    return model_field(
        label, null=True, blank=True,
        validators=[MinValueValidator(low, message), MaxValueValidator(high, message)],
    )


def percent(label):
    return models.DecimalField(
        label, max_digits=5, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(0, "Процентот мора да е 0 - 100."), MaxValueValidator(100, "Процентот мора да е 0 - 100.")],
    )


class Pozar2(models.Model):
    reden_broj = models.PositiveIntegerField("реден број на листот", validators=[MinValueValidator(1)])
    godina = models.PositiveSmallIntegerField(
        "година", validators=[MinValueValidator(YEAR_MIN), MaxValueValidator(YEAR_MAX)]
    )

    # 1. Локација
    opstina = code(cb.Opstina, "1.1 општина", "opstinasifra")
    naseleno_mesto_sifra = count("1.2 најблиско населено место – шифра")
    naseleno_mesto_ime = models.CharField("1.2 најблиско населено место", max_length=120, blank=True)
    pobliska_lokacija = models.CharField("1.3 поблиска локација", max_length=255, blank=True)
    granka_dejnost_sifra = models.CharField("1.4 гранка на дејност – шифра", max_length=10, blank=True)
    topo_sekcija = models.CharField("1.5 топографска карта 1:25000 – секција", max_length=10, blank=True)
    topo_kvadrant = models.CharField("1.5 топографска карта – квадрант", max_length=10, blank=True)
    korisnik = models.CharField("1.6 корисник", max_length=255, blank=True)
    sopstvenik = models.CharField("1.7 сопственик", max_length=255, blank=True)
    # 2. Време на делување
    vreme_nastanuvanje = moment("2.1 време на настанување")
    vreme_otkrivanje = moment("2.2 откривање")
    vreme_prijavuvanje = moment("2.3 време на пријавување на пожарот")
    vreme_pristignuvanje = moment("2.4 време на пристигнување на пожарот")
    vreme_lokaliziranje = moment("2.5 време на локализирање на пожарот")
    vreme_likvidiranje = moment("2.6 време на ликвидирање на пожарот")
    # 3. Откривање
    otkril = code(cb.P2Otkril, "3.1 пожарот го открил", "otkrilsifra")
    blizina = code(cb.P2Blizina, "3.2 пожарот е настанат во близина на", "blizinasifra")
    # 4. Начин на предизвикување и причини
    prirodno = code(cb.P2Prirodno, "4.1 природно", "prirodnosifra")
    nebreznost = code(cb.P2Nebreznost, "4.2 небрежност", "nebreznostsifra")
    drugi_pricini = code(cb.P2DrugiPricini, "4.3 други причини", "drugipricinisifra")
    povtoruvanje = code(cb.P2Povtoruvanje, "4.4 дали пожарот се повторувал и колку пати", "povtoruvanjesifra")
    namera = code(cb.DaNe, "4.5 намера", "namerasifra")
    neutvrdeno = code(cb.DaNe, "4.6 неутврдено", "neutvrdenosifra")
    pricinitel = code(cb.P2Pricinitel, "4.7 причинител", "pricinitelsifra")
    pricinitel_ime = models.CharField("4.7 причинител – име", max_length=255, blank=True)
    den = code(cb.P2Den, "4.8 денот кога е настанат пожарот", "densifra")
    # 5. Услови при настанување
    meteo_stanica = models.CharField("5.1 метеоролошка станица", max_length=120, blank=True)
    meteo_stanica_sifra = count("5.1 метеоролошка станица – шифра")
    meteo_cas = ranged("5.1 час", 0, 24, "Часот мора да е 0 - 24.")
    denovi_od_vrnezi = count("5.1 бр. на денови од последните врнежи")
    max_temperatura = models.DecimalField("5.1 максимална температура (°C)", max_digits=6, decimal_places=2, null=True, blank=True)
    relativna_vlaznost = percent("5.1 релативна влажност (%)")
    veter_brzina = amount("5.1 ветер – брзина (km/h)", 6)
    veter_pravec = count("5.1 ветер – правец")
    ekspozicija = count("5.2 експозиција (шифра)")
    naklon = count("5.2 наклон на теренот (шифра)")
    nadmorska_od = count("5.2 надморска височина – од (m)")
    nadmorska_do = count("5.2 надморска височина – до (m)")
    vegetacija = code(cb.P2Vegetacija, "5.3 класи на вегетациски горлив материјал", "vegetacijasifra")
    verojatnost_zapaluvanje = percent("5.4 веројатност на запалување (%)")
    opasnost = code(cb.P2Opasnost, "5.5 степен на опасност", "opasnostsifra")
    # 6.
    tip_pozar = code(cb.P2TipPozar, "6. тип на пожар", "tippozarsifra")
    # 8. Применета тактика
    direktna = code(cb.P2Direktna, "8.1 директна", "direktnasifra")
    indirektna = code(cb.P2Indirektna, "8.2 индиректна", "indirektnasifra")
    retardanti = code(cb.P2Retardanti, "8.3 ретарданти", "retardantisifra")
    # 9. Загуби
    poginati = count("9.1 жртви – погинати")
    povredeni = count("9.1 жртви – повредени")
    vozila_unisteni = count("9.2 возила – уништени")
    vozila_osteteni = count("9.2 возила – оштетени")
    # 10. Земјоделски земјишта и шуми (codes without a printed list: plain numbers, as in Access)
    pasista_sifra = count("10.1 пасишта – шифра")
    namena_suma = ranged("10.2.1 намена на шумата (1–10)", 1, 10, "Намената мора да е 1 - 10.")
    fitocenoza = models.CharField("10.2.2 шумсковегетациски тип (фитоценоза)", max_length=20, blank=True)
    sumskostopanska_edinica = models.CharField("10.2.3 шумскостопанска единица", max_length=60, blank=True)
    vid_suma = ranged("10.2.4 вид на шумата (1–5)", 1, 5, "Видот мора да е 1 - 5.")
    # Потпис
    datum_na_listot = models.DateField("дата (на листот)", null=True, blank=True)
    komandir_na_ceta = models.CharField("командир на чета", max_length=120, blank=True)
    komandant = models.CharField("командант", max_length=120, blank=True)
    napomena = models.TextField("забелешка", blank=True)

    created_at = models.DateTimeField("внесено на", auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="внесено од", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )
    updated_at = models.DateTimeField("последна измена", auto_now=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="изменето од", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    NON_NEGATIVE = [
        "naseleno_mesto_sifra", "meteo_stanica_sifra", "denovi_od_vrnezi", "veter_brzina", "veter_pravec",
        "ekspozicija", "naklon", "nadmorska_od", "nadmorska_do", "poginati", "povredeni",
        "vozila_unisteni", "vozila_osteteni", "pasista_sifra",
    ]

    class Meta:
        db_table = "tbl_pozar2"
        verbose_name = "лист П-2"
        verbose_name_plural = "листови П-2"
        ordering = ["-godina", "-reden_broj"]
        permissions = [("print_pozar2", "Може да печати лист П-2")]
        constraints = [
            models.UniqueConstraint(
                fields=["godina", "reden_broj"], name="p2_unique_godina_broj",
                violation_error_message="Веќе постои лист П-2 со овој реден број за таа година.",
            ),
            models.CheckConstraint(
                condition=Q(godina__gte=YEAR_MIN, godina__lte=YEAR_MAX), name="p2_godina_range",
                violation_error_message="Годината мора да е помеѓу 1990 и 2100.",
            ),
            models.CheckConstraint(condition=Q(reden_broj__gte=1), name="p2_reden_broj_positive"),
            *[
                models.CheckConstraint(
                    condition=Q(**{f"{a}__isnull": True}) | Q(**{f"{b}__isnull": True}) | Q(**{f"{b}__gte": F(a)}),
                    name=f"p2_time_{a[6:]}_le_{b[6:]}", violation_error_message=TIME_ORDER_MESSAGE,
                )
                for a, b in zip(TIME_ORDER, TIME_ORDER[1:])
            ],
            models.CheckConstraint(
                condition=Q(nadmorska_od__isnull=True) | Q(nadmorska_do__isnull=True) | Q(nadmorska_do__gte=F("nadmorska_od")),
                name="p2_nadmorska_do_ge_od",
                violation_error_message="Дел 5.2: надморска височина „до“ не може да е помала од „од“.",
            ),
            models.CheckConstraint(condition=Q(meteo_cas__isnull=True) | Q(meteo_cas__lte=24), name="p2_meteo_cas_range"),
            models.CheckConstraint(
                condition=Q(relativna_vlaznost__isnull=True) | Q(relativna_vlaznost__gte=0, relativna_vlaznost__lte=100),
                name="p2_vlaznost_percent",
            ),
            models.CheckConstraint(
                condition=Q(verojatnost_zapaluvanje__isnull=True)
                | Q(verojatnost_zapaluvanje__gte=0, verojatnost_zapaluvanje__lte=100),
                name="p2_verojatnost_percent",
            ),
            models.CheckConstraint(
                condition=Q(namena_suma__isnull=True) | Q(namena_suma__gte=1, namena_suma__lte=10), name="p2_namena_range"
            ),
            models.CheckConstraint(
                condition=Q(vid_suma__isnull=True) | Q(vid_suma__gte=1, vid_suma__lte=5), name="p2_vid_suma_range"
            ),
            models.CheckConstraint(condition=Q(veter_brzina__isnull=True) | Q(veter_brzina__gte=0), name="p2_veter_nonneg"),
        ]
        indexes = [models.Index(fields=["vreme_nastanuvanje"])]

    def __str__(self):
        return f"П-2 бр. {self.reden_broj}/{self.godina}"

    @property
    def broj(self):
        return f"{self.reden_broj}/{self.godina}"

    @classmethod
    def next_number(cls, godina):
        last = cls.objects.filter(godina=godina).aggregate(m=models.Max("reden_broj"))["m"]
        return (last or 0) + 1

    def create_grid_rows(self):
        """Pre-create every row printed on the paper form (Access: P2KreirajRedovi)."""
        for grid in GRIDS:
            grid.create_rows(self)

    @property
    def odziv_minuti(self):
        if self.vreme_prijavuvanje and self.vreme_pristignuvanje:
            return round((self.vreme_pristignuvanje - self.vreme_prijavuvanje).total_seconds() / 60)
        return None

    @property
    def traenje_casovi(self):
        if self.vreme_nastanuvanje and self.vreme_likvidiranje:
            return round((self.vreme_likvidiranje - self.vreme_nastanuvanje).total_seconds() / 3600, 1)
        return None

    # Fields the 19 statistics reports group or calculate by (statistika/reports.py).
    # (label, tab, "is missing" as a query on a queryset annotated with `ha`, "is missing" for one sheet)
    STAT_CHECKS = [
        ("Општина (1.1)", "t1", Q(opstina__isnull=True), lambda s: s.opstina_id is None),
        ("Време на настанување (2.1)", "t2", Q(vreme_nastanuvanje__isnull=True), lambda s: s.vreme_nastanuvanje is None),
        ("Време на пријавување (2.3)", "t2", Q(vreme_prijavuvanje__isnull=True), lambda s: s.vreme_prijavuvanje is None),
        ("Време на пристигнување (2.4)", "t2", Q(vreme_pristignuvanje__isnull=True), lambda s: s.vreme_pristignuvanje is None),
        ("Време на ликвидирање (2.6)", "t2", Q(vreme_likvidiranje__isnull=True), lambda s: s.vreme_likvidiranje is None),
        ("Причина (4.1–4.6)", "t3",
         Q(prirodno__isnull=True, nebreznost__isnull=True, drugi_pricini__isnull=True)
         & ~Q(namera_id=1) & ~Q(neutvrdeno_id=1),
         lambda s: s.prirodno_id is None and s.nebreznost_id is None and s.drugi_pricini_id is None
         and s.namera_id != 1 and s.neutvrdeno_id != 1),
        ("Тип на пожар (6)", "t4", Q(tip_pozar__isnull=True), lambda s: s.tip_pozar_id is None),
        ("Опожарена површина (9.3)", "t6", Q(ha__isnull=True) | Q(ha=0),
         lambda s: not (getattr(s, "ha", None) if hasattr(s, "ha") else s.steta_vkupno()["ha"])),
    ]

    def missing_for_stats(self):
        return [(label, tab) for label, tab, _, empty in self.STAT_CHECKS if empty(self)]

    @classmethod
    def incomplete_q(cls):
        """Needs a queryset annotated with `ha` (p2.views.with_totals)."""
        q = Q(pk__in=[])
        for _, _, missing, _ in cls.STAT_CHECKS:
            q |= missing
        return q

    def steta_vkupno(self):
        """9.3 totals: burnt area (ha) and losses (x 1.000 den)."""
        s = self.steta.aggregate(d=Sum("drzavni_ha"), p=Sum("privatni_ha"), o=Sum("drugi_ha"), z=Sum("zaguba_000den"))
        ha = sum(v or 0 for v in (s["d"], s["p"], s["o"]))
        return {"ha": ha, "zaguba": s["z"] or 0}


class GridRow(models.Model):
    """Base for the fixed-row tables; each subclass declares `pozar2`, its key field(s) in KEYS and values."""

    class Meta:
        abstract = True

    def __str__(self):
        return f"{self.pozar2} – {self.row_label()}"

    def row_label(self):
        return " / ".join(getattr(self, k).naziv for k in self.KEYS)


def nonneg(*fields, prefix):
    return [
        models.CheckConstraint(
            condition=Q(**{f"{f}__isnull": True}) | Q(**{f"{f}__gte": 0}), name=f"{prefix}_{f}_nonneg",
            violation_error_message=NEG,
        )
        for f in fields
    ]


def num(label):
    return models.DecimalField(
        label, max_digits=12, decimal_places=2, null=True, blank=True, validators=[MinValueValidator(0, NEG)]
    )


def key(model, label, column):
    return models.ForeignKey(model, verbose_name=label, on_delete=models.PROTECT, db_column=column, related_name="+")


class Gasnaci(GridRow):
    """7.1 Гасначи (број на луѓе)."""

    KEYS = ["grupa"]
    pozar2 = models.ForeignKey(Pozar2, on_delete=models.CASCADE, db_column="p2id", related_name="gasnaci")
    grupa = key(cb.P2Gasnaci, "гасначи", "grupasifra")
    broj_lugje = count("број на луѓе")

    class Meta:
        db_table = "tbl_pozar2gasnaci"
        verbose_name = "П-2 7.1 гасначи"
        ordering = ["grupa"]
        constraints = [models.UniqueConstraint(fields=["pozar2", "grupa"], name="p2_gasnaci_once")]


class Vozila(GridRow):
    """7.2 Сувоземни возила и воздухоплови."""

    KEYS = ["vozilo"]
    pozar2 = models.ForeignKey(Pozar2, on_delete=models.CASCADE, db_column="p2id", related_name="vozila")
    vozilo = key(cb.P2Vozilo, "возило", "vozilosifra")
    broj = count("број")
    broj_isfrluvanja = count("бр. на исфрлувања")

    class Meta:
        db_table = "tbl_pozar2vozila"
        verbose_name = "П-2 7.2 возила"
        ordering = ["vozilo"]
        constraints = [
            models.UniqueConstraint(fields=["pozar2", "vozilo"], name="p2_vozila_once"),
            models.CheckConstraint(
                condition=Q(broj_isfrluvanja__isnull=True) | Q(vozilo__in=AIRCRAFT),
                name="p2_isfrluvanja_only_aircraft", violation_error_message=DROPS_MESSAGE,
            ),
        ]


class Steta(GridRow):
    """9.3 Директна материјална штета: површина (ha) и загуби (x 1.000 ден)."""

    KEYS = ["kategorija"]
    pozar2 = models.ForeignKey(Pozar2, on_delete=models.CASCADE, db_column="p2id", related_name="steta")
    kategorija = key(cb.P2KategorijaSteta, "категорија", "kategorijasifra")
    drzavni_ha = num("државни (ha)")
    privatni_ha = num("приватни (ha)")
    drugi_ha = num("други (ha)")
    zaguba_000den = num("загуби (x 1.000 ден)")

    class Meta:
        db_table = "tbl_pozar2steta"
        verbose_name = "П-2 9.3 штета"
        ordering = ["kategorija"]
        constraints = [
            models.UniqueConstraint(fields=["pozar2", "kategorija"], name="p2_steta_once"),
            *nonneg("drzavni_ha", "privatni_ha", "drugi_ha", "zaguba_000den", prefix="p2_steta"),
        ]


class Zemjodelski(GridRow):
    """10.1 Структура на опожарената површина (пов. / кол.)."""

    KEYS = ["kultura"]
    pozar2 = models.ForeignKey(Pozar2, on_delete=models.CASCADE, db_column="p2id", related_name="zemjodelski")
    kultura = key(cb.P2Kultura, "култура", "kulturasifra")
    drz_pov = num("државни – пов.")
    drz_kol = num("државни – кол.")
    priv_pov = num("приватни – пов.")
    priv_kol = num("приватни – кол.")
    drug_pov = num("други – пов.")
    drug_kol = num("други – кол.")

    class Meta:
        db_table = "tbl_pozar2zemjodelski"
        verbose_name = "П-2 10.1 земјоделски"
        ordering = ["kultura"]
        constraints = [
            models.UniqueConstraint(fields=["pozar2", "kultura"], name="p2_zemjodelski_once"),
            *nonneg("drz_pov", "drz_kol", "priv_pov", "priv_kol", "drug_pov", "drug_kol", prefix="p2_zemj"),
        ]


class Oddel(GridRow):
    """10.2.3 Оддел / пододдел / загрозеност (4 columns on paper)."""

    KEYS = ["kolona"]
    pozar2 = models.ForeignKey(Pozar2, on_delete=models.CASCADE, db_column="p2id", related_name="oddeli")
    kolona = key(cb.P2OddelKolona, "колона", "kolonasifra")
    oddel = models.CharField("оддел", max_length=10, blank=True)
    pododdel = models.CharField("пододдел", max_length=5, blank=True)
    zagrozenost = count("загрозеност")

    class Meta:
        db_table = "tbl_pozar2oddel"
        verbose_name = "П-2 10.2.3 оддел"
        ordering = ["kolona"]
        constraints = [models.UniqueConstraint(fields=["pozar2", "kolona"], name="p2_oddel_once")]


class Suma(GridRow):
    """10.2.4 Структура на опожарена шумска површина: per measure (ha / m³) and age class, groups 1–3 × state/private."""

    KEYS = ["merka", "starost"]
    pozar2 = models.ForeignKey(Pozar2, on_delete=models.CASCADE, db_column="p2id", related_name="sumi")
    merka = key(cb.P2Merka, "мерка", "merkasifra")
    starost = key(cb.P2Starost, "старост", "starostsifra")
    red_sifra = count("шифра (кутија)")
    g1_drz = num("1 – држ.")
    g1_priv = num("1 – прив.")
    g2_drz = num("2 – држ.")
    g2_priv = num("2 – прив.")
    g3_drz = num("3 – држ.")
    g3_priv = num("3 – прив.")

    class Meta:
        db_table = "tbl_pozar2suma"
        verbose_name = "П-2 10.2.4 шуми"
        ordering = ["merka", "starost"]
        constraints = [
            models.UniqueConstraint(fields=["pozar2", "merka", "starost"], name="p2_suma_once"),
            *nonneg("g1_drz", "g1_priv", "g2_drz", "g2_priv", "g3_drz", "g3_priv", prefix="p2_suma"),
        ]


class Grid:
    """One fixed-row table of the paper form: which rows exist and which columns are entered."""

    def __init__(self, model, related_name, prefix, title, values, totals=()):
        self.model, self.related_name, self.prefix, self.title = model, related_name, prefix, title
        self.values, self.totals = values, set(totals)
        self.keys = model.KEYS

    def key_models(self):
        return [self.model._meta.get_field(k).related_model for k in self.keys]

    def key_combinations(self):
        """Every row of the paper table, from the codebooks (all codes, as Access did)."""
        lists = [list(m.objects.order_by("sifra")) for m in self.key_models()]
        return [dict(zip(self.keys, combo)) for combo in product(*lists)]

    def rows(self, sheet):
        return getattr(sheet, self.related_name).select_related(*self.keys).order_by(*self.keys)

    def create_rows(self, sheet):
        existing = set(self.rows(sheet).values_list(*[f"{k}_id" for k in self.keys]))
        for combo in self.key_combinations():
            if tuple(v.pk for v in combo.values()) not in existing:
                self.model.objects.create(pozar2=sheet, **combo)

    @property
    def key_headers(self):
        return [self.model._meta.get_field(k).verbose_name for k in self.keys]

    @property
    def headers(self):
        return [self.model._meta.get_field(v).verbose_name for v in self.values]

    def column_label(self, name):
        return self.model._meta.get_field(name).verbose_name


GRIDS = [
    Grid(Gasnaci, "gasnaci", "g71", "7.1 Гасначи (број на луѓе)", ["broj_lugje"], totals=["broj_lugje"]),
    Grid(Vozila, "vozila", "g72", "7.2 Сувоземни возила и воздухоплови", ["broj", "broj_isfrluvanja"],
         totals=["broj", "broj_isfrluvanja"]),
    Grid(Steta, "steta", "g93", "9.3 Директна материјална штета",
         ["drzavni_ha", "privatni_ha", "drugi_ha", "zaguba_000den"],
         totals=["drzavni_ha", "privatni_ha", "drugi_ha", "zaguba_000den"]),
    Grid(Zemjodelski, "zemjodelski", "g101", "10.1 Структура на опожарената површина",
         ["drz_pov", "drz_kol", "priv_pov", "priv_kol", "drug_pov", "drug_kol"],
         totals=["drz_pov", "drz_kol", "priv_pov", "priv_kol", "drug_pov", "drug_kol"]),
    Grid(Oddel, "oddeli", "g1023", "10.2.3 Оддел / пододдел / загрозеност", ["oddel", "pododdel", "zagrozenost"]),
    Grid(Suma, "sumi", "g1024", "10.2.4 Структура на опожарена површина (по површина ha и по дрвна маса m³)",
         ["red_sifra", "g1_drz", "g1_priv", "g2_drz", "g2_priv", "g3_drz", "g3_priv"],
         totals=["g1_drz", "g1_priv", "g2_drz", "g2_priv", "g3_drz", "g3_priv"]),
]
GRID_BY_PREFIX = {g.prefix: g for g in GRIDS}
