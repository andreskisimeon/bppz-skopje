"""Which P-1 fields must be filled before the sheet is saved (see core/completeness.py)."""

from core.completeness import flatten, one_of, req, when, yes

# Left out on purpose: notes, "оштетена опрема", "III друго – опис", the signature names (командир на чета,
# командант), VII тешкотии (there may be none) and 14. "ТППЕ не учествувала": it lists only reasons for NOT taking part,
# so on the usual sheet (the unit was there) any answer would be false.
RULES = flatten(
    req("ulica_broj", "opstina", "oddalecenost_km", "osteten_ime"),
    one_of("гранка на дејност – шифра или опис", ["granka_dejnost_sifra", "granka_dejnost_opis"]),
    req("sopstvenost", "osiguranost"),
    one_of("4. градежен објект, сообраќајно средство или останато",
           ["gradezen_objekt", "soobrakjajno_sredstvo", "ostanato"]),
    when(lambda d: d.get("gradezen_objekt") is not None, req("polozba", "stepen_ostetuvanje")),
    when(lambda d: d.get("ostanato") is not None, req("ostanato_kolicina")),
    req("predizvikan", "pricina",
        "pozar_nastanal", "vo_rabotno_vreme", "prijava_primena", "dojdeno_na_mesto",
        "pozar_lokaliziran", "pozar_likvidiran", "intervencija_zavrsena", "otkrien", "izvestena",
        "povrsina_pred_doagjanje_m2", "klasa", "takticki_zafat", "nivo_gasnenje", "mlazovi_voda", "mlazovi_pena",
        "broj_strani", "sirenje_vo_sektor", "prosiren_nov_sektor"),
    when(yes("sirenje_vo_sektor"), req("sirenje_vo_sektor_m2")),
    when(yes("prosiren_nov_sektor"), req("prosiren_nov_sektor_m2")),
    req("materijalna_steta_den", "poginati_pozarnikari", "poginati_ostanati", "povredeni_pozarnikari",
        "povredeni_ostanati", "opozarena_povrsina_m2", "voda_l", "penilo_l", "prasok_kg", "co2_kg",
        "podneseni_prijavi", "datum_na_listot"),
)


def incomplete_tabs(sheet):
    """Tabs of a saved P-1 sheet that still have something required empty (for the ✓ in the tab list)."""
    from core.completeness import instance_values, missing_tabs

    from .layout import tab_of_field

    where = tab_of_field()
    tabs = missing_tabs(RULES, instance_values(sheet, where), where)
    if not any(u.broj_pp_vozila is not None or u.broj_ucesnici is not None or u.broj_rabotni_casovi is not None
               for u in sheet.ucesnici.all()):
        tabs.add("t5")
    return tabs
