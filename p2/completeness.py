"""Which P-2 fields must be filled before the sheet is saved (see core/completeness.py)."""

from core.completeness import flatten, grid_has_values, is_filled, one_of, req, when, yes

# Left out on purpose: notes, the causer's name (4.7), the signature names (командир на чета, командант).
CAUSE_FIELDS = ["prirodno", "nebreznost", "drugi_pricini", "namera", "neutvrdeno"]


def cause_given(data):
    return (any(data.get(f) is not None for f in ("prirodno", "nebreznost", "drugi_pricini"))
            or yes("namera")(data) or yes("neutvrdeno")(data))


RULES = flatten(
    req("opstina"),
    one_of("1.2 населено место – шифра или назив", ["naseleno_mesto_sifra", "naseleno_mesto_ime"]),
    req("pobliska_lokacija", "granka_dejnost_sifra", "topo_sekcija", "topo_kvadrant", "korisnik", "sopstvenik",
        "vreme_nastanuvanje", "vreme_otkrivanje", "vreme_prijavuvanje", "vreme_pristignuvanje",
        "vreme_lokaliziranje", "vreme_likvidiranje", "otkril", "blizina"),
    one_of("4.1–4.6 причина (природно, небрежност, други причини, намера „Да“ или неутврдено „Да“)",
           CAUSE_FIELDS, filled=cause_given),
    req("povtoruvanje", "namera", "neutvrdeno"),
    when(lambda d: not yes("neutvrdeno")(d), req("pricinitel")),
    req("den"),
    one_of("5.1 метеоролошка станица – назив или шифра", ["meteo_stanica", "meteo_stanica_sifra"]),
    req("meteo_cas", "denovi_od_vrnezi", "max_temperatura", "relativna_vlaznost", "veter_brzina", "veter_pravec",
        "ekspozicija", "naklon", "nadmorska_od", "nadmorska_do", "vegetacija", "verojatnost_zapaluvanje",
        "opasnost", "tip_pozar"),
    one_of("8. тактика: директна, индиректна или ретарданти", ["direktna", "indirektna", "retardanti"]),
    req("poginati", "povredeni", "vozila_unisteni", "vozila_osteteni"),
    when(lambda d: d.get("namena_suma") is not None,
         req("fitocenoza", "sumskostopanska_edinica", "vid_suma")),
    req("datum_na_listot"),
)


def check_tables(form, formsets):
    """Rules that need the fixed-row tables. Adds the errors; returns [(label, tab)] for the summary."""
    data = getattr(form, "cleaned_data", {}) or {}
    missing = []

    def need(prefix, label, tab):
        fs = formsets[prefix]
        if not grid_has_values(fs):
            fs._non_form_errors = fs.error_class(list(fs.non_form_errors()) + [f"Внесете барем еден ред ({label})."])
            missing.append((label, tab))

    need("g71", "7.1 гасначи", "t5")
    # 9.3: a burnt area above 0 ha (the statistics need it; losses alone are not enough).
    ha = sum((getattr(f, "cleaned_data", None) or {}).get(c) or 0
             for f in formsets["g93"].forms for c in ("drzavni_ha", "privatni_ha", "drugi_ha"))
    if not ha > 0:
        fs = formsets["g93"]
        fs._non_form_errors = fs.error_class(list(fs.non_form_errors()) + [
            "Внесете опожарена површина (ha) поголема од 0 во барем еден ред (9.3)."])
        missing.append(("9.3 опожарена површина (ha)", "t6"))
    agri = is_filled(data.get("pasista_sifra")) or grid_has_values(formsets["g101"])
    forest = is_filled(data.get("namena_suma"))
    if not (agri or forest):
        message = "Пополнете 10.1 (земјоделски земјишта) или 10.2 (шуми)."
        for name in ("pasista_sifra", "namena_suma"):
            if name not in form.errors:
                form.add_error(name, message)
        missing.append(("10. земјоделски земјишта (10.1) или шуми (10.2)", "t7"))
    if forest:
        need("g1023", "10.2.3 оддел / пододдел", "t8")
        need("g1024", "10.2.4 структура на опожарената шума", "t8")
    return missing


def incomplete_tabs(sheet):
    """Tabs of a saved P-2 sheet that still have something required empty (for the ✓ in the tab list)."""
    from core.completeness import instance_values, missing_tabs

    from .layout import tab_of_field

    where = tab_of_field()
    values = instance_values(sheet, where)
    tabs = missing_tabs(RULES, values, where)

    def any_value(rows, cols):
        return any(getattr(r, c) not in (None, "") for r in rows for c in cols)

    if not any_value(sheet.gasnaci.all(), ["broj_lugje"]):
        tabs.add("t5")
    if not sheet.steta_vkupno()["ha"] > 0:
        tabs.add("t6")
    agri = is_filled(values.get("pasista_sifra")) or any_value(
        sheet.zemjodelski.all(), ["drz_pov", "drz_kol", "priv_pov", "priv_kol", "drug_pov", "drug_kol"])
    forest = is_filled(values.get("namena_suma"))
    if not (agri or forest):
        tabs.add("t7")
    if forest and not (any_value(sheet.oddeli.all(), ["oddel", "pododdel", "zagrozenost"])
                       and any_value(sheet.sumi.all(), ["red_sifra", "g1_drz", "g1_priv", "g2_drz", "g2_priv",
                                                         "g3_drz", "g3_priv"])):
        tabs.add("t8")
    return tabs
