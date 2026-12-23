"""Read P-2 sheets and their six tables from an Access back end (see p1.access_import)."""

import hashlib
from datetime import datetime
from decimal import Decimal
from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import transaction

from audit.context import acting_as
from codebooks import models as cb
from p1.access_import import _FileUpload, _locate, convert, read_table

from .models import AIRCRAFT, Gasnaci, Oddel, Pozar2, Steta, Suma, Vozila, Zemjodelski

P2_COLUMNS = {
    "OpstinaSifra": ("opstina", cb.Opstina),
    "NaselenoMestoSifra": ("naseleno_mesto_sifra", int),
    "NaselenoMestoIme": ("naseleno_mesto_ime", str),
    "PobliskaLokacija": ("pobliska_lokacija", str),
    "GrankaDejnostSifra": ("granka_dejnost_sifra", str),
    "TopoSekcija": ("topo_sekcija", str),
    "TopoKvadrant": ("topo_kvadrant", str),
    "Korisnik": ("korisnik", str),
    "Sopstvenik": ("sopstvenik", str),
    "VremeNastanuvanje": ("vreme_nastanuvanje", datetime),
    "VremeOtkrivanje": ("vreme_otkrivanje", datetime),
    "VremePrijavuvanje": ("vreme_prijavuvanje", datetime),
    "VremePristignuvanje": ("vreme_pristignuvanje", datetime),
    "VremeLokaliziranje": ("vreme_lokaliziranje", datetime),
    "VremeLikvidiranje": ("vreme_likvidiranje", datetime),
    "OtkrilSifra": ("otkril", cb.P2Otkril),
    "BlizinaSifra": ("blizina", cb.P2Blizina),
    "PrirodnoSifra": ("prirodno", cb.P2Prirodno),
    "NebreznostSifra": ("nebreznost", cb.P2Nebreznost),
    "DrugiPriciniSifra": ("drugi_pricini", cb.P2DrugiPricini),
    "PovtoruvanjeSifra": ("povtoruvanje", cb.P2Povtoruvanje),
    "NameraSifra": ("namera", cb.DaNe),
    "NeutvrdenoSifra": ("neutvrdeno", cb.DaNe),
    "PricinitelSifra": ("pricinitel", cb.P2Pricinitel),
    "PricinitelIme": ("pricinitel_ime", str),
    "DenSifra": ("den", cb.P2Den),
    "MeteoStanica": ("meteo_stanica", str),
    "MeteoStanicaSifra": ("meteo_stanica_sifra", int),
    "MeteoCas": ("meteo_cas", int),
    "DenoviOdVrnezi": ("denovi_od_vrnezi", int),
    "MaxTemperatura": ("max_temperatura", Decimal),
    "RelativnaVlaznost": ("relativna_vlaznost", Decimal),
    "VeterBrzina": ("veter_brzina", Decimal),
    "VeterPravec": ("veter_pravec", int),
    "Ekspozicija": ("ekspozicija", int),
    "Naklon": ("naklon", int),
    "NadmorskaOd": ("nadmorska_od", int),
    "NadmorskaDo": ("nadmorska_do", int),
    "VegetacijaSifra": ("vegetacija", cb.P2Vegetacija),
    "VerojatnostZapaluvanje": ("verojatnost_zapaluvanje", Decimal),
    "OpasnostSifra": ("opasnost", cb.P2Opasnost),
    "TipPozarSifra": ("tip_pozar", cb.P2TipPozar),
    "DirektnaSifra": ("direktna", cb.P2Direktna),
    "IndirektnaSifra": ("indirektna", cb.P2Indirektna),
    "RetardantiSifra": ("retardanti", cb.P2Retardanti),
    "Poginati": ("poginati", int),
    "Povredeni": ("povredeni", int),
    "VozilaUnisteni": ("vozila_unisteni", int),
    "VozilaOsteteni": ("vozila_osteteni", int),
    "PasistaSifra": ("pasista_sifra", int),
    "NamenaSumaSifra": ("namena_suma", int),
    "Fitocenoza": ("fitocenoza", str),
    "SumskostopanskaEdinica": ("sumskostopanska_edinica", str),
    "VidSumaSifra": ("vid_suma", int),
    "DatumNaListot": ("datum_na_listot", "date"),
    "KomandirNaCeta": ("komandir_na_ceta", str),
    "Komandant": ("komandant", str),
    "Napomena": ("napomena", str),
}

# Access table -> (model, {Access column: (field, kind)})
P2_GRIDS = {
    "tbl_Pozar2Gasnaci": (Gasnaci, {"GrupaSifra": ("grupa", cb.P2Gasnaci), "BrojLugje": ("broj_lugje", int)}),
    "tbl_Pozar2Vozila": (Vozila, {"VoziloSifra": ("vozilo", cb.P2Vozilo), "Broj": ("broj", int),
                                  "BrojIsfrluvanja": ("broj_isfrluvanja", int)}),
    "tbl_Pozar2Steta": (Steta, {"KategorijaSifra": ("kategorija", cb.P2KategorijaSteta), "Drzavni_ha": ("drzavni_ha", Decimal),
                                "Privatni_ha": ("privatni_ha", Decimal), "Drugi_ha": ("drugi_ha", Decimal),
                                "Zaguba_000den": ("zaguba_000den", Decimal)}),
    "tbl_Pozar2Zemjodelski": (Zemjodelski, {"KulturaSifra": ("kultura", cb.P2Kultura), "Drz_Pov": ("drz_pov", Decimal),
                                            "Drz_Kol": ("drz_kol", Decimal), "Priv_Pov": ("priv_pov", Decimal),
                                            "Priv_Kol": ("priv_kol", Decimal), "Drug_Pov": ("drug_pov", Decimal),
                                            "Drug_Kol": ("drug_kol", Decimal)}),
    "tbl_Pozar2Oddel": (Oddel, {"KolonaSifra": ("kolona", cb.P2OddelKolona), "Oddel": ("oddel", str),
                                "Pododdel": ("pododdel", str), "Zagrozenost": ("zagrozenost", int)}),
    "tbl_Pozar2Suma": (Suma, {"MerkaSifra": ("merka", cb.P2Merka), "StarostSifra": ("starost", cb.P2Starost),
                              "RedSifra": ("red_sifra", int), "G1_Drz": ("g1_drz", Decimal), "G1_Priv": ("g1_priv", Decimal),
                              "G2_Drz": ("g2_drz", Decimal), "G2_Priv": ("g2_priv", Decimal),
                              "G3_Drz": ("g3_drz", Decimal), "G3_Priv": ("g3_priv", Decimal)}),
}


def import_p2(accdb, documents_dir=None, dry_run=False, log=print):
    from dokumenti import storage
    from dokumenti.models import Dokument

    stats = {"sheets": 0, "skipped": 0, "rows": 0, "documents": 0, "documents_missing": 0, "documents_refused": 0, "documents_of_skipped_sheets": 0,
             "documents_already_there": 0}
    id_map, skipped_ids, earlier = {}, set(), {}  # earlier: sheets imported by a previous run (same fire)
    with storage.removed_on_error() as saved, transaction.atomic(), acting_as(f"увоз од Access ({Path(accdb).name})"):
        for row in read_table(accdb, "tbl_Pozar2"):
            try:
                godina, broj = int(row["Godina"]), int(float(row["RedenBroj"]))
            except ValueError:
                raise ValueError(f"П-2 со P2ID {row['P2ID']}: реден број „{row['RedenBroj']}“, година "
                                 f"„{row['Godina']}“ не се броеви; поправете ги во Access") from None
            if Pozar2.objects.filter(godina=godina, reden_broj=broj).exists():
                stats["skipped"] += 1
                existing = Pozar2.objects.get(godina=godina, reden_broj=broj)
                if row.get("VremeNastanuvanje") and existing.vreme_nastanuvanje == convert(row["VremeNastanuvanje"], datetime):
                    earlier[row["P2ID"]] = existing  # same fire: its missing scans are still brought in
                    log(f"skip   П-2 {broj}/{godina}: already in the database")
                else:
                    skipped_ids.add(row["P2ID"])
                    log(f"CONFLICT П-2 {broj}/{godina}: a different fire has this number here; sheet and scans not imported")
                continue
            sheet = Pozar2(godina=godina, reden_broj=broj)
            try:  # name the sheet and column that stop the import
                for column, (field, kind) in P2_COLUMNS.items():
                    setattr(sheet, field, convert(row.get(column), kind))
                column = "(проверка на листот)"
                sheet.full_clean()
            except Exception as exc:
                raise ValueError(f"П-2 {broj}/{godina}, колона {column}: {exc}") from exc
            sheet.save()
            if row.get("VnesenoNa"):
                Pozar2.objects.filter(pk=sheet.pk).update(created_at=convert(row["VnesenoNa"], datetime))
            id_map[row["P2ID"]] = sheet
            stats["sheets"] += 1
            log(f"import П-2 {broj}/{godina}")
        for table, (model, columns) in P2_GRIDS.items():
            for row in read_table(accdb, table):
                sheet = id_map.get(row["P2ID"])
                if sheet is None:
                    continue
                obj = model(pozar2=sheet, **{f: convert(row.get(c), k) for c, (f, k) in columns.items()})
                if model is Vozila and obj.broj_isfrluvanja == 0 and obj.vozilo_id not in AIRCRAFT:
                    obj.broj_isfrluvanja = None  # 0 drops of a tractor
                obj.full_clean(exclude=["pozar2"])  # e.g. drops only for aircraft
                obj.save()
                stats["rows"] += 1
        for sheet in id_map.values():
            sheet.create_grid_rows()  # rows missing in Access
        for row in read_table(accdb, "tbl_Dokument"):
            sheet = id_map.get(row.get("P2ID")) or earlier.get(row.get("P2ID"))
            if sheet is None:
                if row.get("P2ID") in skipped_ids:  # shown in the summary: a re-run does not bring these scans
                    stats["documents_of_skipped_sheets"] += 1
                continue
            source = _locate(row["PatekaDatoteka"], documents_dir)
            if source is None:
                stats["documents_missing"] += 1
                log(f"  missing file for П-2 {sheet.broj}: {row['PatekaDatoteka']}")
                continue
            if row.get("P2ID") in earlier and Dokument.objects.filter(
                    pozar2=sheet, sha256=hashlib.sha256(source.read_bytes()).hexdigest()).exists():
                stats["documents_already_there"] += 1
                continue
            with open(source, "rb") as fh:
                upload = _FileUpload(fh, source.name)
                try:
                    content_type = storage.validate_upload(upload)
                except ValidationError as exc:  # Access took any file (Word, very large): the sheets still come in
                    stats["documents_refused"] += 1
                    log(f"  REFUSED file for П-2 {sheet.broj}: {exc.messages[0]}")
                    continue
                if dry_run:  # only check the file: a dry run must not copy anything to disk
                    stats["documents"] += 1
                    continue
                rel, size, digest = storage.save(upload, storage.folder_for("P2", sheet.godina, sheet.reden_broj))
                saved.append(rel)
            Dokument.objects.create(
                pozar2=sheet, tip=convert(row["TipDokumentSifra"], cb.TipDokument), opis=row.get("Opis") or "",
                ime_datoteka=rel.rsplit("/", 1)[-1], pateka=rel, golemina=size, content_type=content_type, sha256=digest,
            )
            stats["documents"] += 1
        if dry_run:
            transaction.set_rollback(True)
    return stats
