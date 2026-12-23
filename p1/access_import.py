"""
Read P-1 sheets from an Access back end (TPPE_Pozari_Data*.accdb) with mdbtools.

Used to load the demo sheets now and any real sheets at go-live (phase 5).
Each sheet is matched on (year, number): existing sheets are skipped, never
overwritten. Requires the `mdb-export` command (package mdbtools).
"""

import csv
import hashlib
import io
import shutil
import subprocess
from datetime import datetime
from decimal import Decimal
from pathlib import Path, PureWindowsPath
from zoneinfo import ZoneInfo

from django.core.exceptions import ValidationError
from django.db import transaction

from audit.context import acting_as
from codebooks import models as cb

from .models import Pozar, PozarUcesnik

LOCAL = ZoneInfo("Europe/Skopje")
DT = "%Y-%m-%d %H:%M:%S"

# Access column -> (model field, kind). kind: str, int, dec, dt, date, or a codebook model.
P1_COLUMNS = {
    "UlicaBroj": ("ulica_broj", str),
    "OpstinaSifra": ("opstina", cb.Opstina),
    "OddalecenostKm": ("oddalecenost_km", Decimal),
    "OstetenIme": ("osteten_ime", str),
    "GrankaDejnostSifra": ("granka_dejnost_sifra", str),
    "GrankaDejnostOpis": ("granka_dejnost_opis", str),
    "SopstvenostSifra": ("sopstvenost", cb.Sopstvenost),
    "OsiguranostSifra": ("osiguranost", cb.Osiguranost),
    "GradezenObjektSifra": ("gradezen_objekt", cb.GradezenObjekt),
    "PolozbaSifra": ("polozba", cb.PolozbaProstorii),
    "StepenOstetuvanjeSifra": ("stepen_ostetuvanje", cb.StepenOstetuvanje),
    "SoobrakjajnoSredstvoSifra": ("soobrakjajno_sredstvo", cb.SoobrakjajnoSredstvo),
    "OstanatoSifra": ("ostanato", cb.Ostanato),
    "OstanatoKolicina": ("ostanato_kolicina", Decimal),
    "OstanatoOpis": ("ostanato_opis", str),
    "PredizvikanSifra": ("predizvikan", cb.Predizvikan),
    "PricinaSifra": ("pricina", cb.Pricina),
    "PozarNastanal": ("pozar_nastanal", datetime),
    "VoRabotnoVremeSifra": ("vo_rabotno_vreme", cb.DaNe),
    "PrijavaPrimena": ("prijava_primena", datetime),
    "DojdenoNaMesto": ("dojdeno_na_mesto", datetime),
    "PozarLokaliziran": ("pozar_lokaliziran", datetime),
    "PozarLikvidiran": ("pozar_likvidiran", datetime),
    "IntervencijaZavrsena": ("intervencija_zavrsena", datetime),
    "OtkrienSifra": ("otkrien", cb.Otkrien),
    "IzvestenaSifra": ("izvestena", cb.Izvestena),
    "PovrsinaPredDoagjanje_m2": ("povrsina_pred_doagjanje_m2", Decimal),
    "KlasaSifra": ("klasa", cb.KlasaPozar),
    "TaktickiZafatSifra": ("takticki_zafat", cb.TaktickiZafat),
    "NivoGasnenjeSifra": ("nivo_gasnenje", cb.NivoGasnenje),
    "MlazoviVoda": ("mlazovi_voda", int),
    "MlazoviPena": ("mlazovi_pena", int),
    "BrojStraniSifra": ("broj_strani", cb.BrojStrani),
    "SirenjeVoSektorSifra": ("sirenje_vo_sektor", cb.DaNe),
    "SirenjeVoSektor_m2": ("sirenje_vo_sektor_m2", Decimal),
    "ProsirenNovSektorSifra": ("prosiren_nov_sektor", cb.DaNe),
    "ProsirenNovSektor_m2": ("prosiren_nov_sektor_m2", Decimal),
    "MaterijalnaSteta_den": ("materijalna_steta_den", Decimal),
    "PoginatiPozarnikari": ("poginati_pozarnikari", int),
    "PoginatiOstanati": ("poginati_ostanati", int),
    "PovredeniPozarnikari": ("povredeni_pozarnikari", int),
    "PovredeniOstanati": ("povredeni_ostanati", int),
    "OpozarenaPovrsina_m2": ("opozarena_povrsina_m2", Decimal),
    "Voda_l": ("voda_l", Decimal),
    "Penilo_l": ("penilo_l", Decimal),
    "Prasok_kg": ("prasok_kg", Decimal),
    "CO2_kg": ("co2_kg", Decimal),
    "OstetenaOprema": ("ostetena_oprema", str),
    "TPPENeUcestvuvalaSifra": ("tppe_ne_ucestvuvala", cb.NeUcestvuvala),
    "PodneseniPrijaviSifra": ("podneseni_prijavi", cb.PodneseniPrijavi),
    "DatumNaListot": ("datum_na_listot", "date"),
    "KomandirNaCeta": ("komandir_na_ceta", str),
    "Komandant": ("komandant", str),
    "Napomena": ("napomena", str),
}


def read_table(accdb, table):
    if shutil.which("mdb-export") is None:
        raise RuntimeError("mdb-export not found: install mdbtools (apt-get install mdbtools).")
    out = subprocess.run(
        ["mdb-export", "-D", DT, "-T", DT, str(accdb), table],
        check=True, capture_output=True, text=True, encoding="utf-8",
    ).stdout
    return list(csv.DictReader(io.StringIO(out)))


def convert(value, kind):
    if value is None or value == "":
        return "" if kind is str else None
    if kind is str:
        return value
    if kind is int:
        return int(float(value))
    if kind is Decimal:
        return Decimal(value).quantize(Decimal("0.01"))
    if kind is datetime:
        return datetime.strptime(value, DT).replace(tzinfo=LOCAL)
    if kind == "date":
        return datetime.strptime(value, DT).date()
    return kind.objects.get(sifra=int(value))  # codebook: same codes as Access


def import_p1(accdb, documents_dir=None, dry_run=False, log=print):
    """
    Returns a dict with counts. documents_dir: the Access DokumentiRoot folder,
    if the scans should be copied too (paths are re-based onto it).
    """
    from dokumenti import storage
    from dokumenti.models import Dokument

    sheets = read_table(accdb, "tbl_Pozar")
    ucesnici = read_table(accdb, "tbl_PozarUcesnik")
    teskotii = read_table(accdb, "tbl_PozarTeskotija")
    dokumenti = read_table(accdb, "tbl_Dokument")
    stats = {"sheets": 0, "skipped": 0, "participants": 0, "difficulties": 0, "documents": 0, "documents_missing": 0, "documents_refused": 0,
             "documents_of_skipped_sheets": 0,
             "documents_already_there": 0}
    id_map, skipped_ids, earlier = {}, set(), {}  # earlier: sheets imported by a previous run (same fire)
    with storage.removed_on_error() as saved, transaction.atomic(), acting_as(f"увоз од Access ({Path(accdb).name})"):
        for row in sheets:
            try:
                godina, broj = int(row["Godina"]), int(float(row["RedenBroj"]))
            except ValueError:
                raise ValueError(f"П-1 со PozarID {row['PozarID']}: реден број „{row['RedenBroj']}“, година "
                                 f"„{row['Godina']}“ не се броеви; поправете ги во Access") from None
            if Pozar.objects.filter(godina=godina, reden_broj=broj).exists():
                stats["skipped"] += 1
                existing = Pozar.objects.get(godina=godina, reden_broj=broj)
                if row.get("PozarNastanal") and existing.pozar_nastanal == convert(row["PozarNastanal"], datetime):
                    earlier[row["PozarID"]] = existing  # same fire: its missing scans are still brought in
                    log(f"skip   П-1 {broj}/{godina}: already in the database")
                else:
                    skipped_ids.add(row["PozarID"])
                    log(f"CONFLICT П-1 {broj}/{godina}: a different fire has this number here; sheet and scans not imported")
                continue
            sheet = Pozar(godina=godina, reden_broj=broj)
            try:  # name the sheet and column that stop the import
                for column, (field, kind) in P1_COLUMNS.items():
                    setattr(sheet, field, convert(row.get(column), kind))
                column = "(проверка на листот)"
                sheet.full_clean()
            except Exception as exc:
                raise ValueError(f"П-1 {broj}/{godina}, колона {column}: {exc}") from exc
            sheet.save()
            if row.get("VnesenoNa"):
                Pozar.objects.filter(pk=sheet.pk).update(created_at=convert(row["VnesenoNa"], datetime))
            id_map[row["PozarID"]] = sheet
            stats["sheets"] += 1
            log(f"import П-1 {broj}/{godina}")
        for row in ucesnici:
            sheet = id_map.get(row["PozarID"])
            if sheet is None:
                continue
            PozarUcesnik.objects.create(
                pozar=sheet,
                tip_ucesnik=convert(row["TipUcesnikSifra"], cb.TipUcesnik),
                broj_pp_vozila=convert(row["BrojPPVozila"], int),
                broj_ucesnici=convert(row["BrojUcesnici"], int),
                broj_rabotni_casovi=convert(row["BrojRabotniCasovi"], Decimal),
            )
            stats["participants"] += 1
        for row in teskotii:
            sheet = id_map.get(row["PozarID"])
            if sheet is not None:
                sheet.teskotii.add(convert(row["TeskotijaSifra"], cb.Teskotija))
                stats["difficulties"] += 1
        for sheet in id_map.values():
            sheet.create_participant_rows()  # any type missing in Access
        for row in dokumenti:
            sheet = id_map.get(row.get("PozarID")) or earlier.get(row.get("PozarID"))
            if sheet is None:
                if row.get("PozarID") in skipped_ids:  # shown in the summary: a re-run does not bring these scans
                    stats["documents_of_skipped_sheets"] += 1
                continue
            source = _locate(row["PatekaDatoteka"], documents_dir)
            if source is None:
                stats["documents_missing"] += 1
                log(f"  missing file for П-1 {sheet.broj}: {row['PatekaDatoteka']}")
                continue
            if row.get("PozarID") in earlier and Dokument.objects.filter(
                    pozar=sheet, sha256=hashlib.sha256(source.read_bytes()).hexdigest()).exists():
                stats["documents_already_there"] += 1
                continue
            with open(source, "rb") as fh:
                upload = _FileUpload(fh, source.name)
                try:
                    content_type = storage.validate_upload(upload)
                except ValidationError as exc:  # Access took any file (Word, very large): the sheets still come in
                    stats["documents_refused"] += 1
                    log(f"  REFUSED file for П-1 {sheet.broj}: {exc.messages[0]}")
                    continue
                if dry_run:  # only check the file: a dry run must not copy anything to disk
                    stats["documents"] += 1
                    continue
                rel, size, digest = storage.save(upload, storage.folder_for("", sheet.godina, sheet.reden_broj))
                saved.append(rel)
            Dokument.objects.create(
                pozar=sheet, tip=convert(row["TipDokumentSifra"], cb.TipDokument), opis=row.get("Opis") or "",
                ime_datoteka=rel.rsplit("/", 1)[-1], pateka=rel, golemina=size, content_type=content_type, sha256=digest,
            )
            stats["documents"] += 1
        if dry_run:
            transaction.set_rollback(True)
    return stats


def _locate(windows_path, documents_dir):
    """Map \\\\SERVER\\TPPE\\Dokumenti\\2026\\3\\x.jpg onto documents_dir/2026/3/x.jpg."""
    if not documents_dir:
        return None
    parts = PureWindowsPath(windows_path).parts
    root = Path(documents_dir)
    for i in range(len(parts)):
        candidate = root.joinpath(*parts[i:])
        if candidate.is_file():
            return candidate
    for i in range(len(parts)):  # Windows does not tell S.JPG from s.jpg
        here = root
        for part in parts[i:]:
            here = next((x for x in here.iterdir() if x.name.lower() == part.lower()), None) if here.is_dir() else None
            if here is None:
                break
        else:
            if here.is_file():
                return here
    return None


class _FileUpload:
    """Minimal UploadedFile stand-in for storage.save / validate_upload."""

    def __init__(self, fh, name):
        self._fh, self.name = fh, name
        fh.seek(0, 2)
        self.size = fh.tell()
        fh.seek(0)

    def read(self, n=-1):
        return self._fh.read(n)

    def seek(self, pos):
        self._fh.seek(pos)

    def chunks(self, size=1024 * 1024):
        self._fh.seek(0)
        while chunk := self._fh.read(size):
            yield chunk
