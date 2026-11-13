"""
The 7 tabs of the P-1 form, in the order of the paper sheet and the Access form
(analysis/sys_Polinja.csv, tab titles from sys_Tekst tab1..tab7).
"""

TABS = [
    ("t1", "1–3 Место / оштетен", [
        ("1. Место на пожарот", ["ulica_broj", "opstina", "oddalecenost_km"]),
        ("2. Оштетен", ["osteten_ime", "granka_dejnost_sifra", "granka_dejnost_opis"]),
        ("3. Сопственост и осигуреност", ["sopstvenost", "osiguranost"]),
    ]),
    ("t2", "4–6 Објект / причина", [
        ("4. Објектот каде е настанат пожарот", [
            "gradezen_objekt", "polozba", "stepen_ostetuvanje", "soobrakjajno_sredstvo",
            "ostanato", "ostanato_kolicina", "ostanato_opis",
        ]),
        ("5. Пожарот е предизвикан", ["predizvikan"]),
        ("6. Причина за пожарот", ["pricina"]),
    ]),
    ("t3", "7–9 Време", [
        ("7. Време кога настанал пожарот и интервенција", [
            "pozar_nastanal", "vo_rabotno_vreme", "prijava_primena", "dojdeno_na_mesto",
            "pozar_lokaliziran", "pozar_likvidiran", "intervencija_zavrsena",
        ]),
        ("8. Пожарот е откриен", ["otkrien"]),
        ("9. ТПП е известена", ["izvestena"]),
    ]),
    ("t4", "10 Тактички настап", [
        ("10. Тактички настап", [
            "povrsina_pred_doagjanje_m2", "klasa", "takticki_zafat", "nivo_gasnenje",
            "mlazovi_voda", "mlazovi_pena", "broj_strani",
            "sirenje_vo_sektor", "sirenje_vo_sektor_m2", "prosiren_nov_sektor", "prosiren_nov_sektor_m2",
        ]),
        ("VII. Тешкотии при интервенцијата (може повеќе)", ["teskotii"]),
    ]),
    ("t5", "11 Учесници", []),  # participant grid
    ("t6", "12–15 Последици", [
        ("12. Последици од пожарот", [
            "materijalna_steta_den", "poginati_pozarnikari", "poginati_ostanati",
            "povredeni_pozarnikari", "povredeni_ostanati", "opozarena_povrsina_m2",
        ]),
        ("13. Потрошени средства за гасење и оштетена опрема", [
            "voda_l", "penilo_l", "prasok_kg", "co2_kg", "ostetena_oprema",
        ]),
        ("14. ТППЕ не учествувала", ["tppe_ne_ucestvuvala"]),
        ("15. Поднесени пријави", ["podneseni_prijavi"]),
    ]),
    ("t7", "Потпис и документи", [
        ("Потпис", ["datum_na_listot", "komandir_na_ceta", "komandant", "napomena"]),
    ]),
]

HEADER_FIELDS = ["reden_broj", "godina"]


def tab_of_field():
    return {f: key for key, _, sections in TABS for _, fields in sections for f in fields}
