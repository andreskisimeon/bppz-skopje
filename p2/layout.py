"""
The 9 tabs of the P-2 form, in the order of the paper sheet and the Access form
(analysis/sys_Polinja.csv, tab titles sys_Tekst p2tab1..p2tab9). Each tab has
field sections and the fixed-row tables (by Grid prefix) shown on it.
"""

TABS = [
    ("t1", "1 Локација", [
        ("1. Локација", [
            "opstina", "naseleno_mesto_sifra", "naseleno_mesto_ime", "pobliska_lokacija", "granka_dejnost_sifra",
            "topo_sekcija", "topo_kvadrant", "korisnik", "sopstvenik",
        ]),
    ], []),
    ("t2", "2–3 Време / откривање", [
        ("2. Време на делување", [
            "vreme_nastanuvanje", "vreme_otkrivanje", "vreme_prijavuvanje", "vreme_pristignuvanje",
            "vreme_lokaliziranje", "vreme_likvidiranje",
        ]),
        ("3. Откривање", ["otkril", "blizina"]),
    ], []),
    ("t3", "4 Причини", [
        ("4. Начин на предизвикување и причини за пожарот", [
            "prirodno", "nebreznost", "drugi_pricini", "povtoruvanje", "namera", "neutvrdeno",
            "pricinitel", "pricinitel_ime", "den",
        ]),
    ], []),
    ("t4", "5–6 Услови / тип", [
        ("5.1 Метеоролошки податоци", [
            "meteo_stanica", "meteo_stanica_sifra", "meteo_cas", "denovi_od_vrnezi", "max_temperatura",
            "relativna_vlaznost", "veter_brzina", "veter_pravec",
        ]),
        ("5.2 Орографија", ["ekspozicija", "naklon", "nadmorska_od", "nadmorska_do"]),
        ("5.3–5.5 Вегетација и степен на опасност", ["vegetacija", "verojatnost_zapaluvanje", "opasnost"]),
        ("6. Тип на пожар", ["tip_pozar"]),
    ], []),
    ("t5", "7 Ангажирање", [], ["g71", "g72"]),
    ("t6", "8–9 Тактика / загуби", [
        ("8. Применета тактика на гаснење и средства", ["direktna", "indirektna", "retardanti"]),
        ("9. Загуби", ["poginati", "povredeni", "vozila_unisteni", "vozila_osteteni"]),
    ], ["g93"]),
    ("t7", "10.1 Земјоделски", [
        ("10.1 Земјоделски земјишта", ["pasista_sifra"]),
    ], ["g101"]),
    ("t8", "10.2 Шуми", [
        ("10.2 Шуми", ["namena_suma", "fitocenoza", "sumskostopanska_edinica", "vid_suma"]),
    ], ["g1023", "g1024"]),
    ("t9", "Потпис и документи", [
        ("Потпис", ["datum_na_listot", "komandir_na_ceta", "komandant", "napomena"]),
    ], []),
]

HEADER_FIELDS = ["reden_broj", "godina"]
FORM_FIELDS = HEADER_FIELDS + [f for _, _, sections, _ in TABS for _, fields in sections for f in fields]


def tab_of_field():
    return {f: key for key, _, sections, _ in TABS for _, fields in sections for f in fields}


def tab_of_grid():
    return {g: key for key, _, _, grids in TABS for g in grids}
