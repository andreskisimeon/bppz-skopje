"""
The 43 codebooks (шифрарници) of the Access system `TPPE_Pozari`.

Every codebook keeps the Access table name, its codes (`sifra`) and names (`naziv`)
unchanged, so existing paper forms, reports and imports still match. Generated from
analysis/schema_access_as_postgres.sql; the data comes from analysis/codebooks/*.csv
(`manage.py import_codebooks`).
"""

from django.db import models


class Codebook(models.Model):
    sifra = models.PositiveIntegerField("шифра", primary_key=True)
    naziv = models.CharField("назив", max_length=120)
    aktiven = models.BooleanField(
        "активен",
        default=True,
        help_text="Неактивните шифри остануваат во старите листови, но не се нудат при нов внес.",
    )

    # Name of the table in the Access database (e.g. "lkp_Opstina").
    access_table = ""
    # Section of the paper form, from the Access table description.
    section = ""
    form = ""  # "P-1", "P-2" or "" (shared)

    class Meta:
        abstract = True
        ordering = ["sifra"]

    def __str__(self):
        return f"{self.sifra} – {self.naziv}"


class Opstina(Codebook):
    access_table = "lkp_Opstina"
    section = ""
    form = ""

    class Meta(Codebook.Meta):
        db_table = "lkp_opstina"
        verbose_name = "Општина"
        verbose_name_plural = "Општо · Општина"


class Sopstvenost(Codebook):
    access_table = "lkp_Sopstvenost"
    section = "3."
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_sopstvenost"
        verbose_name = "Сопственост"
        verbose_name_plural = "П-1 · 3. Сопственост"


class Osiguranost(Codebook):
    access_table = "lkp_Osiguranost"
    section = "3."
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_osiguranost"
        verbose_name = "Осигуреност"
        verbose_name_plural = "П-1 · 3. Осигуреност"


class GradezenObjekt(Codebook):
    access_table = "lkp_GradezenObjekt"
    section = "4.Iа"
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_gradezenobjekt"
        verbose_name = "Градежни објекти"
        verbose_name_plural = "П-1 · 4.Iа Градежни објекти"


class PolozbaProstorii(Codebook):
    access_table = "lkp_PolozbaProstorii"
    section = "4.Iб"
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_polozbaprostorii"
        verbose_name = "Положба на просториите"
        verbose_name_plural = "П-1 · 4.Iб Положба на просториите"


class StepenOstetuvanje(Codebook):
    access_table = "lkp_StepenOstetuvanje"
    section = "4.Iв"
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_stepenostetuvanje"
        verbose_name = "Степен на оштетување"
        verbose_name_plural = "П-1 · 4.Iв Степен на оштетување"


class SoobrakjajnoSredstvo(Codebook):
    access_table = "lkp_SoobrakjajnoSredstvo"
    section = "4.II"
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_soobrakjajnosredstvo"
        verbose_name = "Сообраќајно средство"
        verbose_name_plural = "П-1 · 4.II Сообраќајно средство"


class Ostanato(Codebook):
    access_table = "lkp_Ostanato"
    section = "4.III"
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_ostanato"
        verbose_name = "Останато"
        verbose_name_plural = "П-1 · 4.III Останато"


class Predizvikan(Codebook):
    access_table = "lkp_Predizvikan"
    section = "5."
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_predizvikan"
        verbose_name = "Пожарот е предизвикан"
        verbose_name_plural = "П-1 · 5. Пожарот е предизвикан"


class Pricina(Codebook):
    access_table = "lkp_Pricina"
    section = "6."
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_pricina"
        verbose_name = "Причина за пожарот"
        verbose_name_plural = "П-1 · 6. Причина за пожарот"


class DaNe(Codebook):
    access_table = "lkp_DaNe"
    section = ""
    form = ""

    class Meta(Codebook.Meta):
        db_table = "lkp_dane"
        verbose_name = "Да / Не"
        verbose_name_plural = "Општо · Да / Не"


class Otkrien(Codebook):
    access_table = "lkp_Otkrien"
    section = "8."
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_otkrien"
        verbose_name = "Пожарот е откриен"
        verbose_name_plural = "П-1 · 8. Пожарот е откриен"


class Izvestena(Codebook):
    access_table = "lkp_Izvestena"
    section = "9."
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_izvestena"
        verbose_name = "ТПП е известена"
        verbose_name_plural = "П-1 · 9. ТПП е известена"


class KlasaPozar(Codebook):
    access_table = "lkp_KlasaPozar"
    section = "10."
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_klasapozar"
        verbose_name = "Класа на пожар"
        verbose_name_plural = "П-1 · 10. Класа на пожар"


class TaktickiZafat(Codebook):
    access_table = "lkp_TaktickiZafat"
    section = "10.I"
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_taktickizafat"
        verbose_name = "Тактички зафати"
        verbose_name_plural = "П-1 · 10.I Тактички зафати"


class NivoGasnenje(Codebook):
    access_table = "lkp_NivoGasnenje"
    section = "10.II"
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_nivogasnenje"
        verbose_name = "Ниво на гаснење"
        verbose_name_plural = "П-1 · 10.II Ниво на гаснење"


class BrojStrani(Codebook):
    access_table = "lkp_BrojStrani"
    section = "10.IV"
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_brojstrani"
        verbose_name = "Од колку страни е гаснет"
        verbose_name_plural = "П-1 · 10.IV Од колку страни е гаснет"


class Teskotija(Codebook):
    access_table = "lkp_Teskotija"
    section = "10.VII"
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_teskotija"
        verbose_name = "Тешкотии при интервенцијата"
        verbose_name_plural = "П-1 · 10.VII Тешкотии при интервенцијата"


class TipUcesnik(Codebook):
    access_table = "lkp_TipUcesnik"
    section = "11."
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_tipucesnik"
        verbose_name = "Учесници"
        verbose_name_plural = "П-1 · 11. Учесници"


class NeUcestvuvala(Codebook):
    access_table = "lkp_NeUcestvuvala"
    section = "14."
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_neucestvuvala"
        verbose_name = "ТППЕ не учествувала"
        verbose_name_plural = "П-1 · 14. ТППЕ не учествувала"


class PodneseniPrijavi(Codebook):
    access_table = "lkp_PodneseniPrijavi"
    section = "15."
    form = "P-1"

    class Meta(Codebook.Meta):
        db_table = "lkp_podneseniprijavi"
        verbose_name = "Поднесени пријави"
        verbose_name_plural = "П-1 · 15. Поднесени пријави"


class TipDokument(Codebook):
    access_table = "lkp_TipDokument"
    section = ""
    form = ""

    class Meta(Codebook.Meta):
        db_table = "lkp_tipdokument"
        verbose_name = "Тип на документ"
        verbose_name_plural = "Општо · Тип на документ"


class P2Otkril(Codebook):
    access_table = "lkp_P2_Otkril"
    section = "3.1"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_otkril"
        verbose_name = "П-2: Пожарот го открил"
        verbose_name_plural = "П-2 · 3.1 Пожарот го открил"


class P2Blizina(Codebook):
    access_table = "lkp_P2_Blizina"
    section = "3.2"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_blizina"
        verbose_name = "П-2: Настанат во близина на"
        verbose_name_plural = "П-2 · 3.2 Настанат во близина на"


class P2Prirodno(Codebook):
    access_table = "lkp_P2_Prirodno"
    section = "4.1"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_prirodno"
        verbose_name = "П-2: Природно"
        verbose_name_plural = "П-2 · 4.1 Природно"


class P2Nebreznost(Codebook):
    access_table = "lkp_P2_Nebreznost"
    section = "4.2"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_nebreznost"
        verbose_name = "П-2: Небрежност"
        verbose_name_plural = "П-2 · 4.2 Небрежност"


class P2DrugiPricini(Codebook):
    access_table = "lkp_P2_DrugiPricini"
    section = "4.3"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_drugipricini"
        verbose_name = "П-2: Други причини"
        verbose_name_plural = "П-2 · 4.3 Други причини"


class P2Povtoruvanje(Codebook):
    access_table = "lkp_P2_Povtoruvanje"
    section = "4.4"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_povtoruvanje"
        verbose_name = "П-2: Повторување"
        verbose_name_plural = "П-2 · 4.4 Повторување"


class P2Pricinitel(Codebook):
    access_table = "lkp_P2_Pricinitel"
    section = "4.7"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_pricinitel"
        verbose_name = "П-2: Причинител"
        verbose_name_plural = "П-2 · 4.7 Причинител"


class P2Den(Codebook):
    access_table = "lkp_P2_Den"
    section = "4.8"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_den"
        verbose_name = "П-2: Денот кога е настанат"
        verbose_name_plural = "П-2 · 4.8 Денот кога е настанат"


class P2Vegetacija(Codebook):
    access_table = "lkp_P2_Vegetacija"
    section = "5.3"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_vegetacija"
        verbose_name = "П-2: Класи на вегетациски горлив материјал"
        verbose_name_plural = "П-2 · 5.3 Класи на вегетациски горлив материјал"


class P2Opasnost(Codebook):
    access_table = "lkp_P2_Opasnost"
    section = "5.5"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_opasnost"
        verbose_name = "П-2: Степен на опасност"
        verbose_name_plural = "П-2 · 5.5 Степен на опасност"


class P2TipPozar(Codebook):
    access_table = "lkp_P2_TipPozar"
    section = "6."
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_tippozar"
        verbose_name = "П-2: Тип на пожар"
        verbose_name_plural = "П-2 · 6. Тип на пожар"


class P2Gasnaci(Codebook):
    access_table = "lkp_P2_Gasnaci"
    section = "7.1"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_gasnaci"
        verbose_name = "П-2: Гасначи"
        verbose_name_plural = "П-2 · 7.1 Гасначи"


class P2Vozilo(Codebook):
    access_table = "lkp_P2_Vozilo"
    section = "7.2"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_vozilo"
        verbose_name = "П-2: Сувоземни возила и воздухоплови"
        verbose_name_plural = "П-2 · 7.2 Сувоземни возила и воздухоплови"


class P2Direktna(Codebook):
    access_table = "lkp_P2_Direktna"
    section = "8.1"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_direktna"
        verbose_name = "П-2: Директна тактика"
        verbose_name_plural = "П-2 · 8.1 Директна тактика"


class P2Indirektna(Codebook):
    access_table = "lkp_P2_Indirektna"
    section = "8.2"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_indirektna"
        verbose_name = "П-2: Индиректна тактика"
        verbose_name_plural = "П-2 · 8.2 Индиректна тактика"


class P2Retardanti(Codebook):
    access_table = "lkp_P2_Retardanti"
    section = "8.3"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_retardanti"
        verbose_name = "П-2: Ретарданти"
        verbose_name_plural = "П-2 · 8.3 Ретарданти"


class P2KategorijaSteta(Codebook):
    access_table = "lkp_P2_KategorijaSteta"
    section = "9.3"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_kategorijasteta"
        verbose_name = "П-2: Директна материјална штета"
        verbose_name_plural = "П-2 · 9.3 Директна материјална штета"


class P2Kultura(Codebook):
    access_table = "lkp_P2_Kultura"
    section = "10.1"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_kultura"
        verbose_name = "П-2: Структура на опожарената површина"
        verbose_name_plural = "П-2 · 10.1 Структура на опожарената површина"


class P2OddelKolona(Codebook):
    access_table = "lkp_P2_OddelKolona"
    section = "10.2.3"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_oddelkolona"
        verbose_name = "П-2: Колона (оддел)"
        verbose_name_plural = "П-2 · 10.2.3 Колона (оддел)"


class P2Merka(Codebook):
    access_table = "lkp_P2_Merka"
    section = "10.2.4"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_merka"
        verbose_name = "П-2: Мерка"
        verbose_name_plural = "П-2 · 10.2.4 Мерка"


class P2Starost(Codebook):
    access_table = "lkp_P2_Starost"
    section = "10.2.4"
    form = "P-2"

    class Meta(Codebook.Meta):
        db_table = "lkp_p2_starost"
        verbose_name = "П-2: Старост"
        verbose_name_plural = "П-2 · 10.2.4 Старост"


# In the same order as in the Access database.
CODEBOOK_MODELS = [
    Opstina,
    Sopstvenost,
    Osiguranost,
    GradezenObjekt,
    PolozbaProstorii,
    StepenOstetuvanje,
    SoobrakjajnoSredstvo,
    Ostanato,
    Predizvikan,
    Pricina,
    DaNe,
    Otkrien,
    Izvestena,
    KlasaPozar,
    TaktickiZafat,
    NivoGasnenje,
    BrojStrani,
    Teskotija,
    TipUcesnik,
    NeUcestvuvala,
    PodneseniPrijavi,
    TipDokument,
    P2Otkril,
    P2Blizina,
    P2Prirodno,
    P2Nebreznost,
    P2DrugiPricini,
    P2Povtoruvanje,
    P2Pricinitel,
    P2Den,
    P2Vegetacija,
    P2Opasnost,
    P2TipPozar,
    P2Gasnaci,
    P2Vozilo,
    P2Direktna,
    P2Indirektna,
    P2Retardanti,
    P2KategorijaSteta,
    P2Kultura,
    P2OddelKolona,
    P2Merka,
    P2Starost,
]
