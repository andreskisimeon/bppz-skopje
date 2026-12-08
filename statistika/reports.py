"""
The 19 statistics queries of the Access front end (Source/build_fe.py), ported to
PostgreSQL one to one: same rows, same columns, same order. Each report may be
limited to one year (the year of the sheet).

Times are converted to Europe/Skopje before taking the year/month, as Access
stored local times.
"""

from dataclasses import dataclass, field

LOCAL = "AT TIME ZONE 'Europe/Skopje'"
MIN = "EXTRACT(EPOCH FROM ({b} - {a})) / 60"

# 9.3 totals per P-2 sheet (Access STETA_SUB).
STETA_SUB = """(SELECT s.p2id, SUM(COALESCE(s.drzavni_ha,0)+COALESCE(s.privatni_ha,0)+COALESCE(s.drugi_ha,0)) AS ha,
 SUM(COALESCE(s.zaguba_000den,0)) AS zaguba FROM tbl_pozar2steta s GROUP BY s.p2id)"""


@dataclass
class Column:
    label: str
    kind: str = "text"  # text, int, num, num1, dt, link
    total: bool = False


@dataclass
class Report:
    key: str
    access_name: str
    form: str  # "P-1" or "P-2"
    title: str
    sql: str  # uses {year_p} (P-1 alias p / P-2 alias p) where a year filter applies
    columns: list = field(default_factory=list)
    note: str = ""
    year_expr: str = "p.godina"  # reports grouped by the fire's year filter by that year, not the sheet's

    def query(self, year):
        cond = f"{self.year_expr} = %(year)s" if year else "TRUE"
        return self.sql.format(year=cond), {"year": year}


def c(label, kind="text", total=False):
    return Column(label, kind, total)


REPORTS = [
    # ------------------------------------------------------------------ P-1
    Report("p1-pregled", "qry_PregledPozari", "P-1", "Преглед на сите пожари", f"""
SELECT p.id, p.godina, p.reden_broj, p.pozar_nastanal, p.ulica_broj, o.naziv, g.naziv, s.naziv, pr.naziv, ci.naziv, k.naziv,
 p.materijalna_steta_den, p.opozarena_povrsina_m2,
 COALESCE(p.poginati_pozarnikari,0)+COALESCE(p.poginati_ostanati,0),
 COALESCE(p.povredeni_pozarnikari,0)+COALESCE(p.povredeni_ostanati,0),
 ROUND({MIN.format(a='p.prijava_primena', b='p.dojdeno_na_mesto')}),
 ROUND({MIN.format(a='p.prijava_primena', b='p.intervencija_zavrsena')})
FROM tbl_pozar p
 LEFT JOIN lkp_opstina o ON p.opstinasifra=o.sifra
 LEFT JOIN lkp_gradezenobjekt g ON p.gradezenobjektsifra=g.sifra
 LEFT JOIN lkp_soobrakjajnosredstvo s ON p.soobrakjajnosredstvosifra=s.sifra
 LEFT JOIN lkp_predizvikan pr ON p.predizvikansifra=pr.sifra
 LEFT JOIN lkp_pricina ci ON p.pricinasifra=ci.sifra
 LEFT JOIN lkp_klasapozar k ON p.klasasifra=k.sifra
WHERE {{year}}
ORDER BY p.pozar_nastanal DESC NULLS LAST, p.godina DESC, p.reden_broj DESC""",
        [c("ИД", "link"), c("Година", "int"), c("Реден број", "int"), c("Настанал", "dt"), c("Улица и број"), c("Општина"),
         c("Градежен објект"), c("Сообраќајно средство"), c("Предизвикан"), c("Причина"), c("Класа"),
         c("Штета (ден)", "num", True), c("Површина (m²)", "num", True), c("Погинати", "int", True),
         c("Повредени", "int", True), c("Одзив (мин)", "int"), c("Траење интервенција (мин)", "int")]),
    Report("p1-godina-mesec", "qry_Stat_PoGodinaMesec", "P-1", "По година и месец", f"""
SELECT EXTRACT(YEAR FROM p.pozar_nastanal {LOCAL})::int, EXTRACT(MONTH FROM p.pozar_nastanal {LOCAL})::int, COUNT(*),
 SUM(p.materijalna_steta_den), SUM(p.opozarena_povrsina_m2),
 SUM(COALESCE(p.poginati_pozarnikari,0)+COALESCE(p.poginati_ostanati,0)),
 SUM(COALESCE(p.povredeni_pozarnikari,0)+COALESCE(p.povredeni_ostanati,0))
FROM tbl_pozar p WHERE p.pozar_nastanal IS NOT NULL AND {{year}}
GROUP BY 1, 2 ORDER BY 1 DESC, 2 DESC""",
        [c("Година", "int"), c("Месец", "int"), c("Број пожари", "int", True), c("Вкупна штета (ден)", "num", True),
         c("Вкупна површина (m²)", "num", True), c("Погинати", "int", True), c("Повредени", "int", True)], year_expr=f"EXTRACT(YEAR FROM p.pozar_nastanal {LOCAL})::int"),
    Report("p1-opstina", "qry_Stat_PoOpstina", "P-1", "По општина", f"""
SELECT o.naziv, COUNT(p.id), SUM(p.materijalna_steta_den),
 ROUND(AVG({MIN.format(a='p.prijava_primena', b='p.dojdeno_na_mesto')})::numeric, 1)
FROM tbl_pozar p LEFT JOIN lkp_opstina o ON p.opstinasifra=o.sifra
WHERE {{year}}
GROUP BY o.naziv ORDER BY COUNT(p.id) DESC, o.naziv""",
        [c("Општина"), c("Број пожари", "int", True), c("Вкупна штета (ден)", "num", True), c("Просечен одзив (мин)", "num1")]),
    Report("p1-pricina", "qry_Stat_PoPricina", "P-1", "По причина", """
SELECT ci.sifra, ci.naziv, COUNT(p.id), SUM(p.materijalna_steta_den)
FROM lkp_pricina ci LEFT JOIN tbl_pozar p ON ci.sifra=p.pricinasifra AND {year}
GROUP BY ci.sifra, ci.naziv ORDER BY ci.sifra""",
        [c("Шифра", "int"), c("Причина"), c("Број пожари", "int", True), c("Вкупна штета (ден)", "num", True)]),
    Report("p1-objekt", "qry_Stat_PoObjekt", "P-1", "По објект", """
SELECT g.sifra, g.naziv, COUNT(p.id), SUM(p.materijalna_steta_den)
FROM lkp_gradezenobjekt g LEFT JOIN tbl_pozar p ON g.sifra=p.gradezenobjektsifra AND {year}
GROUP BY g.sifra, g.naziv ORDER BY g.sifra""",
        [c("Шифра", "int"), c("Градежен објект"), c("Број пожари", "int", True), c("Вкупна штета (ден)", "num", True)]),
    Report("p1-teskotii", "qry_Stat_Teskotii", "P-1", "Тешкотии", """
SELECT t.sifra, t.naziv, COUNT(p.id)
FROM lkp_teskotija t LEFT JOIN tbl_pozarteskotija pt ON t.sifra=pt.teskotijasifra
 LEFT JOIN tbl_pozar p ON p.id=pt.pozarid AND {year}
GROUP BY t.sifra, t.naziv ORDER BY t.sifra""",
        [c("Шифра", "int"), c("Тешкотија"), c("Број случаи", "int", True)]),
    Report("p1-ucesnici", "qry_Stat_Ucesnici", "P-1", "Учесници", """
SELECT u.naziv, SUM(pu.broj_pp_vozila), SUM(pu.broj_ucesnici), SUM(pu.broj_rabotni_casovi)
FROM lkp_tipucesnik u LEFT JOIN (tbl_pozarucesnik pu JOIN tbl_pozar p ON p.id=pu.pozarid AND {year})
 ON u.sifra=pu.tipucesniksifra
GROUP BY u.sifra, u.naziv ORDER BY u.sifra""",
        [c("Учесници"), c("ПП возила", "int", True), c("Број учесници", "int", True), c("Работни часови", "num", True)]),
    Report("p1-sredstva", "qry_Stat_PotrosenoSredstva", "P-1", "Потрошени средства", f"""
SELECT EXTRACT(YEAR FROM p.pozar_nastanal {LOCAL})::int, SUM(p.voda_l), SUM(p.penilo_l), SUM(p.prasok_kg), SUM(p.co2_kg),
 SUM(p.mlazovi_voda), SUM(p.mlazovi_pena)
FROM tbl_pozar p WHERE p.pozar_nastanal IS NOT NULL AND {{year}} GROUP BY 1 ORDER BY 1 DESC""",
        [c("Година", "int"), c("Вода (л)", "num", True), c("Пенило (л)", "num", True), c("Прашак (кгр)", "num", True),
         c("CO2 (кгр)", "num", True), c("Млазови вода", "int", True), c("Млазови пена", "int", True)], year_expr=f"EXTRACT(YEAR FROM p.pozar_nastanal {LOCAL})::int"),
    Report("p1-bez-dokument", "qry_ListoviBezDokument", "P-1", "Листови без документ", """
SELECT p.id, p.godina, p.reden_broj, p.pozar_nastanal, p.ulica_broj
FROM tbl_pozar p WHERE NOT EXISTS (SELECT 1 FROM tbl_dokument d WHERE d.pozarid=p.id) AND {year}
ORDER BY p.godina DESC, p.reden_broj""",
        [c("ИД", "link"), c("Година", "int"), c("Реден број", "int"), c("Настанал", "dt"), c("Улица и број")]),
    # ------------------------------------------------------------------ P-2
    Report("p2-pregled", "qry_P2_Pregled", "P-2", "Преглед П-2", f"""
SELECT p.id, p.godina, p.reden_broj, p.vreme_nastanuvanje, o.naziv, p.naseleno_mesto_ime, p.pobliska_lokacija,
 t.naziv, op.naziv, st.ha, st.zaguba, p.poginati, p.povredeni,
 ROUND({MIN.format(a='p.vreme_prijavuvanje', b='p.vreme_pristignuvanje')}),
 ROUND(({MIN.format(a='p.vreme_nastanuvanje', b='p.vreme_likvidiranje')} / 60)::numeric, 1)
FROM tbl_pozar2 p
 LEFT JOIN lkp_opstina o ON p.opstinasifra=o.sifra
 LEFT JOIN lkp_p2_tippozar t ON p.tippozarsifra=t.sifra
 LEFT JOIN lkp_p2_opasnost op ON p.opasnostsifra=op.sifra
 LEFT JOIN {STETA_SUB} st ON p.id=st.p2id
WHERE {{year}}
ORDER BY p.godina DESC, p.reden_broj DESC""",
        [c("ИД", "link"), c("Година", "int"), c("Реден број", "int"), c("Настанал", "dt"), c("Општина"), c("Населено место"),
         c("Локација"), c("Тип на пожар"), c("Степен на опасност"), c("Опожарено (ha)", "num", True),
         c("Загуби (x1000 ден)", "num", True), c("Погинати", "int", True), c("Повредени", "int", True),
         c("Одзив (мин)", "int"), c("Траење (часови)", "num1")]),
    Report("p2-bez-dokument", "qry_P2_ListoviBezDokument", "P-2", "Листови без документ", """
SELECT p.id, p.godina, p.reden_broj, p.vreme_nastanuvanje, p.pobliska_lokacija
FROM tbl_pozar2 p WHERE NOT EXISTS (SELECT 1 FROM tbl_dokument d WHERE d.p2id=p.id) AND {year}
ORDER BY p.godina DESC, p.reden_broj""",
        [c("ИД", "link"), c("Година", "int"), c("Реден број", "int"), c("Настанал", "dt"), c("Локација")]),
    Report("p2-godina-mesec", "qry_P2_Stat_PoGodinaMesec", "P-2", "По година и месец", f"""
SELECT EXTRACT(YEAR FROM p.vreme_nastanuvanje {LOCAL})::int, EXTRACT(MONTH FROM p.vreme_nastanuvanje {LOCAL})::int, COUNT(*),
 SUM(st.ha), SUM(st.zaguba), SUM(p.poginati), SUM(p.povredeni)
FROM tbl_pozar2 p LEFT JOIN {STETA_SUB} st ON p.id=st.p2id
WHERE p.vreme_nastanuvanje IS NOT NULL AND {{year}}
GROUP BY 1, 2 ORDER BY 1 DESC, 2 DESC""",
        [c("Година", "int"), c("Месец", "int"), c("Број пожари", "int", True), c("Опожарено (ha)", "num", True),
         c("Загуби (x1000 ден)", "num", True), c("Погинати", "int", True), c("Повредени", "int", True)], year_expr=f"EXTRACT(YEAR FROM p.vreme_nastanuvanje {LOCAL})::int"),
    Report("p2-opstina", "qry_P2_Stat_PoOpstina", "P-2", "По општина", f"""
SELECT o.naziv, COUNT(p.id), SUM(st.ha), SUM(st.zaguba),
 ROUND(AVG({MIN.format(a='p.vreme_prijavuvanje', b='p.vreme_pristignuvanje')})::numeric, 1)
FROM tbl_pozar2 p LEFT JOIN lkp_opstina o ON p.opstinasifra=o.sifra LEFT JOIN {STETA_SUB} st ON p.id=st.p2id
WHERE {{year}}
GROUP BY o.naziv ORDER BY COUNT(p.id) DESC, o.naziv""",
        [c("Општина"), c("Број пожари", "int", True), c("Опожарено (ha)", "num", True), c("Загуби (x1000 ден)", "num", True),
         c("Просечен одзив (мин)", "num1")]),
    Report("p2-pricini", "qry_P2_Stat_Pricini", "P-2", "По причина", """
SELECT * FROM (
 SELECT '4.1 Природно' AS grupa, l.sifra, l.naziv, COUNT(p.id) AS n
 FROM lkp_p2_prirodno l LEFT JOIN tbl_pozar2 p ON l.sifra=p.prirodnosifra AND {year} GROUP BY l.sifra, l.naziv
 UNION ALL
 SELECT '4.2 Небрежност', l.sifra, l.naziv, COUNT(p.id)
 FROM lkp_p2_nebreznost l LEFT JOIN tbl_pozar2 p ON l.sifra=p.nebreznostsifra AND {year} GROUP BY l.sifra, l.naziv
 UNION ALL
 SELECT '4.3 Други причини', l.sifra, l.naziv, COUNT(p.id)
 FROM lkp_p2_drugipricini l LEFT JOIN tbl_pozar2 p ON l.sifra=p.drugipricinisifra AND {year} GROUP BY l.sifra, l.naziv
 UNION ALL
 SELECT '4.5 Намера', 1, 'Да', COUNT(p.id) FROM tbl_pozar2 p WHERE p.namerasifra=1 AND {year}
 UNION ALL
 SELECT '4.6 Неутврдено', 1, 'Да', COUNT(p.id) FROM tbl_pozar2 p WHERE p.neutvrdenosifra=1 AND {year}
) x ORDER BY 1, 2""",
        [c("Група"), c("Шифра", "int"), c("Причина"), c("Број пожари", "int")]),
    Report("p2-tip", "qry_P2_Stat_PoTip", "P-2", "По тип на пожар", f"""
SELECT t.sifra, t.naziv, COUNT(p.id), SUM(st.ha), SUM(st.zaguba)
FROM lkp_p2_tippozar t LEFT JOIN tbl_pozar2 p ON t.sifra=p.tippozarsifra AND {{year}} LEFT JOIN {STETA_SUB} st ON p.id=st.p2id
GROUP BY t.sifra, t.naziv ORDER BY t.sifra""",
        [c("Шифра", "int"), c("Тип на пожар"), c("Број пожари", "int", True), c("Опожарено (ha)", "num", True),
         c("Загуби (x1000 ден)", "num", True)]),
    Report("p2-steta", "qry_P2_Stat_Steta", "P-2", "Материјална штета", """
SELECT p.godina, l.naziv, SUM(s.drzavni_ha), SUM(s.privatni_ha), SUM(s.drugi_ha), SUM(s.zaguba_000den)
FROM tbl_pozar2steta s JOIN tbl_pozar2 p ON s.p2id=p.id JOIN lkp_p2_kategorijasteta l ON s.kategorijasifra=l.sifra
WHERE {year}
GROUP BY p.godina, l.sifra, l.naziv ORDER BY p.godina DESC, l.sifra""",
        [c("Година", "int"), c("Категорија"), c("Државни (ha)", "num", True), c("Приватни (ha)", "num", True),
         c("Други (ha)", "num", True), c("Загуби (x1000 ден)", "num", True)]),
    Report("p2-zemjodelski", "qry_P2_Stat_Zemjodelski", "P-2", "Земјоделски површини", """
SELECT p.godina, l.naziv, SUM(z.drz_pov), SUM(z.drz_kol), SUM(z.priv_pov), SUM(z.priv_kol), SUM(z.drug_pov), SUM(z.drug_kol)
FROM tbl_pozar2zemjodelski z JOIN tbl_pozar2 p ON z.p2id=p.id JOIN lkp_p2_kultura l ON z.kulturasifra=l.sifra
WHERE {year}
GROUP BY p.godina, l.sifra, l.naziv ORDER BY p.godina DESC, l.sifra""",
        [c("Година", "int"), c("Култура"), c("Државни пов", "num", True), c("Државни кол", "num", True),
         c("Приватни пов", "num", True), c("Приватни кол", "num", True), c("Други пов", "num", True), c("Други кол", "num", True)]),
    Report("p2-sumi", "qry_P2_Stat_Sumi", "P-2", "Шуми", """
SELECT p.godina, m.naziv, a.naziv, SUM(s.g1_drz), SUM(s.g1_priv), SUM(s.g2_drz), SUM(s.g2_priv), SUM(s.g3_drz), SUM(s.g3_priv)
FROM tbl_pozar2suma s JOIN tbl_pozar2 p ON s.p2id=p.id JOIN lkp_p2_merka m ON s.merkasifra=m.sifra
 JOIN lkp_p2_starost a ON s.starostsifra=a.sifra
WHERE {year}
GROUP BY p.godina, m.sifra, m.naziv, a.sifra, a.naziv ORDER BY p.godina DESC, m.sifra, a.sifra""",
        [c("Година", "int"), c("Мерка"), c("Старост"), c("1 држ", "num"), c("1 прив", "num"), c("2 држ", "num"),
         c("2 прив", "num"), c("3 држ", "num"), c("3 прив", "num")],
        note="Збир по колони не се прикажува: површината (ha) и дрвната маса (m³) не се собираат заедно."),
    Report("p2-angazman", "qry_P2_Stat_Angazman", "P-2", "Луѓе и возила", """
SELECT * FROM (
 SELECT '7.1 Гасначи' AS del, l.sifra, l.naziv, SUM(g.broj_lugje) AS broj, 0 AS isfr
 FROM lkp_p2_gasnaci l LEFT JOIN (tbl_pozar2gasnaci g JOIN tbl_pozar2 p ON p.id=g.p2id AND {year}) ON l.sifra=g.grupasifra
 GROUP BY l.sifra, l.naziv
 UNION ALL
 SELECT '7.2 Возила', l.sifra, l.naziv, SUM(v.broj), SUM(v.broj_isfrluvanja)
 FROM lkp_p2_vozilo l LEFT JOIN (tbl_pozar2vozila v JOIN tbl_pozar2 p ON p.id=v.p2id AND {year}) ON l.sifra=v.vozilosifra
 GROUP BY l.sifra, l.naziv
) x ORDER BY 1, 2""",
        [c("Дел"), c("Шифра", "int"), c("Назив"), c("Број", "int"), c("Исфрлувања", "int")]),
]
BY_KEY = {r.key: r for r in REPORTS}
assert len(REPORTS) == 19
