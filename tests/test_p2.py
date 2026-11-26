import shutil
import tempfile
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts import roles
from audit.models import AuditEntry
from codebooks.importer import compare_or_import
from dokumenti.models import Dokument
from p1.models import Pozar
from p2.access_import import import_p2
from p2.forms import grid_formsets
from p2.models import GRIDS, Pozar2, Steta, Vozila

from p2.completeness import RULES as P2_RULES

from .helpers import complete_fields, login_fully, make_user
from .test_p1 import DEMO, HAS_MDBTOOLS, dt

EXPECTED_ROWS = {"g71": 8, "g72": 7, "g93": 4, "g101": 8, "g1023": 4, "g1024": 8}  # checklist item 5


P2_TIMES = {
    "vreme_nastanuvanje": "2026-08-14T13:10", "vreme_otkrivanje": "2026-08-14T13:20",
    "vreme_prijavuvanje": "2026-08-14T13:25", "vreme_pristignuvanje": "2026-08-14T13:47",
    "vreme_lokaliziranje": "2026-08-14T17:00", "vreme_likvidiranje": "2026-08-14T19:10",
}


def complete_p2():
    """Every field and table row the completeness rules require (p2/completeness.py), with valid values.
    Section 10 is answered as agricultural land (10.1 пасишта)."""
    data = complete_fields(Pozar2, P2_RULES, P2_TIMES)
    data.update({"pasista_sifra": "1", "pricinitel": "1", "g71-0-broj_lugje": "5",
                 f"g93-{row_index('g93', kategorija=1)}-drzavni_ha": "1"})
    return data


def new_sheet_post(**overrides):
    """POST data as the browser sends a new, complete P-2 sheet (all paper rows)."""
    sheet = Pozar2()
    data = {**complete_p2(), "reden_broj": "1", "godina": "2026", "naseleno_mesto_ime": "Водно", "opstina": "8"}
    for prefix, fs in grid_formsets(sheet).items():
        data.update({f"{prefix}-TOTAL_FORMS": str(len(fs.forms)), f"{prefix}-INITIAL_FORMS": "0",
                     f"{prefix}-MIN_NUM_FORMS": "0", f"{prefix}-MAX_NUM_FORMS": str(len(fs.forms))})
        for i, f in enumerate(fs.forms):
            for k in fs.grid.keys:
                data[f"{prefix}-{i}-{k}"] = str(f.initial[k].pk)
    data.update(overrides)
    return data


def row_index(grid_prefix, **key_codes):
    """Index of the row with these codes in a new-sheet formset."""
    fs = grid_formsets(Pozar2())[grid_prefix]
    for i, f in enumerate(fs.forms):
        if all(f.initial[k].sifra == v for k, v in key_codes.items()):
            return i
    raise KeyError(key_codes)


class P2Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        compare_or_import(apply=True)
        cls.writer = make_user("vnes", roles=[roles.DATA_ENTRY])
        cls.reader = make_user("citac", roles=[roles.READ_ONLY])
        cls.admin = make_user("admin", roles=[roles.ADMINISTRATOR], is_staff=True)

    def setUp(self):
        self.docs = tempfile.mkdtemp()
        self.override = override_settings(DOCUMENTS_ROOT=Path(self.docs))
        self.override.enable()

    def tearDown(self):
        self.override.disable()
        shutil.rmtree(self.docs, ignore_errors=True)

    def edit_post(self, sheet, **overrides):
        """POST data for editing, built from the page as served."""
        page = self.client.get(f"/p2/{sheet.pk}/")
        form = page.context["form"]
        data = {**complete_p2(), "loaded_version": form["loaded_version"].value(), "reden_broj": str(sheet.reden_broj),
                "godina": str(sheet.godina)}
        for key, _, sections, grids in page.context["tabs"]:
            for grid, fs in grids:
                n = len(fs.forms)
                data.update({f"{grid.prefix}-TOTAL_FORMS": str(n), f"{grid.prefix}-INITIAL_FORMS": str(n),
                             f"{grid.prefix}-MIN_NUM_FORMS": "0", f"{grid.prefix}-MAX_NUM_FORMS": str(n)})
                for i, f in enumerate(fs.forms):
                    data[f"{grid.prefix}-{i}-id"] = str(f.instance.pk)
                    data[f"{grid.prefix}-{i}-pozar2"] = str(sheet.pk)
                    for v in grid.values:
                        value = getattr(f.instance, v)
                        if value is not None:
                            data[f"{grid.prefix}-{i}-{v}"] = str(value)
        data.update(overrides)
        return data


class ModelTests(P2Base):
    def test_grid_rows_match_paper(self):
        sheet = Pozar2.objects.create(godina=2026, reden_broj=1)
        sheet.create_grid_rows()
        sheet.create_grid_rows()  # idempotent
        for grid in GRIDS:
            self.assertEqual(grid.rows(sheet).count(), EXPECTED_ROWS[grid.prefix], grid.prefix)

    def test_own_numbering(self):
        Pozar.objects.create(godina=2026, reden_broj=10)
        Pozar2.objects.create(godina=2026, reden_broj=2)
        self.assertEqual(Pozar2.next_number(2026), 3)
        self.assertEqual(Pozar.next_number(2026), 11)

    def test_database_refuses_drops_for_tractors(self):
        sheet = Pozar2.objects.create(godina=2026, reden_broj=1)
        sheet.create_grid_rows()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Vozila.objects.filter(pozar2=sheet, vozilo_id=4).update(broj_isfrluvanja=2)
        Vozila.objects.filter(pozar2=sheet, vozilo_id=7).update(broj_isfrluvanja=12)  # helicopters: fine

    def test_database_refuses_time_order_and_altitude(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Pozar2.objects.create(godina=2026, reden_broj=1, vreme_lokaliziranje=dt("2026-08-14 16:00"),
                                  vreme_likvidiranje=dt("2026-08-14 15:00"))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Pozar2.objects.create(godina=2026, reden_broj=2, nadmorska_od=800, nadmorska_do=500)

    def test_database_ranges(self):
        for field, value in [("relativna_vlaznost", 120), ("verojatnost_zapaluvanje", -1), ("meteo_cas", 25),
                             ("namena_suma", 11), ("vid_suma", 6)]:
            with self.assertRaises(IntegrityError, msg=field), transaction.atomic():
                Pozar2.objects.create(godina=2026, reden_broj=9, **{field: value})

    def test_rows_once_per_sheet(self):
        sheet = Pozar2.objects.create(godina=2026, reden_broj=1)
        sheet.create_grid_rows()
        with self.assertRaises(IntegrityError), transaction.atomic():
            Steta.objects.create(pozar2=sheet, kategorija_id=1)

    def test_document_belongs_to_exactly_one_sheet(self):
        p1 = Pozar.objects.create(godina=2026, reden_broj=1)
        p2 = Pozar2.objects.create(godina=2026, reden_broj=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Dokument.objects.create(pozar=p1, pozar2=p2, ime_datoteka="a", pateka="a")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Dokument.objects.create(ime_datoteka="b", pateka="b")


class NewSheetTests(P2Base):
    def test_number_prefilled_separately_from_p1(self):
        year = timezone.localdate().year
        Pozar2.objects.create(godina=year, reden_broj=3)
        Pozar.objects.create(godina=year, reden_broj=40)
        login_fully(self.client, self.writer)
        self.assertEqual(self.client.get("/p2/nov/").context["form"]["reden_broj"].value(), 4)

    def test_new_form_shows_all_paper_rows(self):
        login_fully(self.client, self.writer)
        page = self.client.get("/p2/nov/")
        counts = {g.prefix: len(fs.forms) for _, _, _, grids in page.context["tabs"] for g, fs in grids}
        self.assertEqual(counts, EXPECTED_ROWS)

    def test_save_fills_all_six_tables_and_keeps_values(self):
        login_fully(self.client, self.writer)
        prof = row_index("g71", grupa=3)
        heli = row_index("g72", vozilo=7)
        sumi = row_index("g93", kategorija=1)
        suma = row_index("g1024", merka=1, starost=2)
        data = new_sheet_post(**{
            f"g71-{prof}-broj_lugje": "22", f"g72-{heli}-broj": "1", f"g72-{heli}-broj_isfrluvanja": "12",
            f"g93-{sumi}-drzavni_ha": "12.5", f"g93-{sumi}-privatni_ha": "3", f"g93-{sumi}-zaguba_000den": "850",
            f"g1024-{suma}-g1_drz": "7.5", "g1023-0-oddel": "41", "g1023-0-pododdel": "а",
        })
        response = self.client.post("/p2/nov/", data)
        sheet = Pozar2.objects.get(godina=2026, reden_broj=1)
        self.assertEqual(response.status_code, 302)
        for grid in GRIDS:
            self.assertEqual(grid.rows(sheet).count(), EXPECTED_ROWS[grid.prefix], grid.prefix)
        self.assertEqual(sheet.gasnaci.get(grupa_id=3).broj_lugje, 22)
        self.assertEqual(sheet.vozila.get(vozilo_id=7).broj_isfrluvanja, 12)
        self.assertEqual(sheet.steta_vkupno(), {"ha": Decimal("15.5"), "zaguba": Decimal("850")})
        self.assertEqual(sheet.sumi.get(merka_id=1, starost_id=2).g1_drz, Decimal("7.5"))
        self.assertEqual(sheet.oddeli.get(kolona_id=1).oddel, "41")
        self.assertEqual(sheet.created_by, self.writer)

    def test_drops_for_tractors_rejected(self):  # checklist item 7
        login_fully(self.client, self.writer)
        tractors = row_index("g72", vozilo=4)
        response = self.client.post("/p2/nov/", new_sheet_post(**{f"g72-{tractors}-broj_isfrluvanja": "2"}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Бројот на исфрлувања се внесува само за авиони и хеликоптери.")
        self.assertIn("t5", response.context["error_tabs"])
        self.assertFalse(Pozar2.objects.exists())

    def test_liquidation_before_localisation_rejected(self):  # checklist item 8
        login_fully(self.client, self.writer)
        response = self.client.post("/p2/nov/", new_sheet_post(
            vreme_lokaliziranje="2026-08-14T16:00", vreme_likvidiranje="2026-08-14T15:00"))
        self.assertIn("vreme_likvidiranje", response.context["form"].errors)
        self.assertIn("t2", response.context["error_tabs"])
        self.assertFalse(Pozar2.objects.exists())

    def test_altitude_and_percent_checks(self):
        login_fully(self.client, self.writer)
        response = self.client.post("/p2/nov/", new_sheet_post(nadmorska_od="800", nadmorska_do="500", relativna_vlaznost="130"))
        errors = response.context["form"].errors
        self.assertIn("nadmorska_do", errors)
        self.assertIn("relativna_vlaznost", errors)

    def test_rows_cannot_be_added(self):
        login_fully(self.client, self.writer)
        data = new_sheet_post(**{"g93-TOTAL_FORMS": "5", "g93-4-kategorija": "1", "g93-4-drzavni_ha": "1"})
        response = self.client.post("/p2/nov/", data)
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Pozar2.objects.exists())

    def test_duplicate_row_key_rejected(self):
        login_fully(self.client, self.writer)
        data = new_sheet_post(**{"g93-1-kategorija": "1", "g93-1-drzavni_ha": "2", "g93-0-drzavni_ha": "1"})
        self.assertEqual(self.client.post("/p2/nov/", data).status_code, 200)
        self.assertFalse(Pozar2.objects.exists())


class EditSheetTests(P2Base):
    def setUp(self):
        super().setUp()
        self.sheet = Pozar2.objects.create(godina=2026, reden_broj=1)
        self.sheet.create_grid_rows()

    def test_edit_values_and_audit(self):
        login_fully(self.client, self.writer)
        page = self.client.get(f"/p2/{self.sheet.pk}/")
        fs = dict((g.prefix, f) for _, _, _, grids in page.context["tabs"] for g, f in grids)["g72"]
        heli = next(i for i, f in enumerate(fs.forms) if f.instance.vozilo_id == 7)
        response = self.client.post(f"/p2/{self.sheet.pk}/", self.edit_post(self.sheet, **{
            f"g72-{heli}-broj": "2", f"g72-{heli}-broj_isfrluvanja": "30", "pobliska_lokacija": "Јасен"}))
        self.assertEqual(response.status_code, 302)
        self.sheet.refresh_from_db()
        self.assertEqual(self.sheet.pobliska_lokacija, "Јасен")
        self.assertEqual(self.sheet.vozila.get(vozilo_id=7).broj_isfrluvanja, 30)
        self.assertTrue(AuditEntry.objects.filter(action="update", content_type__model="vozila", user=self.writer).exists())

    def test_drops_for_tractors_rejected_on_edit(self):
        login_fully(self.client, self.writer)
        page = self.client.get(f"/p2/{self.sheet.pk}/")
        fs = dict((g.prefix, f) for _, _, _, grids in page.context["tabs"] for g, f in grids)["g72"]
        tractors = next(i for i, f in enumerate(fs.forms) if f.instance.vozilo_id == 4)
        response = self.client.post(f"/p2/{self.sheet.pk}/", self.edit_post(self.sheet, **{f"g72-{tractors}-broj_isfrluvanja": "2"}))
        self.assertContains(response, "само за авиони и хеликоптери")
        self.assertIsNone(self.sheet.vozila.get(vozilo_id=4).broj_isfrluvanja)

    def test_row_key_cannot_be_changed(self):
        login_fully(self.client, self.writer)
        self.client.post(f"/p2/{self.sheet.pk}/", self.edit_post(self.sheet, **{"g72-0-vozilo": "7"}))
        self.assertEqual(sorted(self.sheet.vozila.values_list("vozilo_id", flat=True)), [1, 2, 3, 4, 5, 6, 7])

    def test_concurrent_edit_detected(self):
        login_fully(self.client, self.writer)
        data = self.edit_post(self.sheet, korisnik="Прв")
        Pozar2.objects.filter(pk=self.sheet.pk).update(korisnik="Друг", updated_at=timezone.now())
        self.assertContains(self.client.post(f"/p2/{self.sheet.pk}/", data), "изменет од друг корисник")

    def test_reader_read_only(self):
        login_fully(self.client, self.reader)
        page = self.client.get(f"/p2/{self.sheet.pk}/")
        self.assertTrue(page.context["read_only"])
        self.assertNotContains(page, 'name="save"')
        self.assertEqual(self.client.post(f"/p2/{self.sheet.pk}/", {}).status_code, 403)
        self.assertEqual(self.client.get("/p2/nov/").status_code, 403)

    def test_only_admin_deletes_and_rows_go_too(self):
        login_fully(self.client, self.writer)
        self.assertEqual(self.client.post(f"/p2/{self.sheet.pk}/izbrisi/").status_code, 403)
        login_fully(self.client, self.admin)
        self.client.post(f"/p2/{self.sheet.pk}/izbrisi/")
        self.assertFalse(Pozar2.objects.exists())
        self.assertFalse(Steta.objects.exists())


class ListAndDocumentTests(P2Base):
    def setUp(self):
        super().setUp()
        self.a = Pozar2.objects.create(godina=2026, reden_broj=1, naseleno_mesto_ime="Водно", opstina_id=8)
        self.a.create_grid_rows()
        Steta.objects.filter(pozar2=self.a, kategorija_id=1).update(drzavni_ha=12.5, privatni_ha=3, zaguba_000den=850)
        self.b = Pozar2.objects.create(godina=2026, reden_broj=2)

    def test_list_totals_not_multiplied_by_documents(self):
        for n in range(3):
            Dokument.objects.create(pozar2=self.a, ime_datoteka=f"{n}.pdf", pateka=f"P2/2026/1/{n}.pdf")
        login_fully(self.client, self.reader)
        rows = {s.pk: s for s in self.client.get("/p2/").context["page"]}
        self.assertEqual((rows[self.a.pk].ha, rows[self.a.pk].zaguba, rows[self.a.pk].n_dok), (Decimal("15.5"), Decimal("850"), 3))
        self.assertEqual([s.pk for s in self.client.get("/p2/?bez_dokument=1").context["page"]], [self.b.pk])
        self.assertEqual([s.pk for s in self.client.get("/p2/?q=водно").context["page"]], [self.a.pk])

    def test_scan_goes_to_p2_folder(self):  # checklist item 11 for P-2
        login_fully(self.client, self.writer)
        jpg = (Path(settings.BASE_DIR) / "reference/access-tppe/Obrasci/P2_strana1.jpg").read_bytes()
        self.client.post(f"/p2/{self.a.pk}/dokumenti/", {"datoteki": [SimpleUploadedFile("P2_strana1.jpg", jpg)], "tip": "6"})
        doc = Dokument.objects.get()
        self.assertEqual((doc.pateka, doc.tip.naziv, doc.pozar2), ("P2/2026/1/P2_strana1.jpg", "Скениран лист П-2", self.a))
        self.assertEqual(self.client.get(f"/dokumenti/{doc.pk}/").status_code, 200)
        login_fully(self.client, make_user("nikoj"))
        self.assertEqual(self.client.get(f"/dokumenti/{doc.pk}/").status_code, 404)

    def test_new_sheet_defaults_to_p2_scan_type(self):
        login_fully(self.client, self.writer)
        page = self.client.get(f"/p2/{self.a.pk}/")
        self.assertEqual(page.context["upload_form"]["tip"].value(), 6)

    def test_print_and_pdf(self):  # checklist item 9
        login_fully(self.client, self.reader)
        page = self.client.get(f"/p2/{self.a.pk}/pecati/")
        # Paper layout: 9.3 totals in the boxes, 12,5 + 3 ha = 15,5 ha and 850 x 1.000 den.
        for text in ["ПОЖАР П-2", "1/2026", '<span class="sr">12,5</span>', '<span class="sr">3</span>', '<span class="sr">850</span>',
                     "7.1 Гасначи", "7.2 Сувоземни возила", "9.3", "10.2.3", "10.2.4", "хеликоптери"]:
            self.assertContains(page, text)
        for bad in ["#Error", "#Name?", "None"]:
            self.assertNotContains(page, bad)
        pdf = self.client.get(f"/p2/{self.a.pk}/pdf/")
        self.assertEqual(pdf["Content-Type"], "application/pdf")
        self.assertTrue(pdf.content.startswith(b"%PDF-"))


class AccessImportTests(P2Base):
    def test_demo_import(self):
        if not HAS_MDBTOOLS:
            self.skipTest("mdbtools not installed")
        stats = import_p2(DEMO, log=lambda *a: None)
        self.assertEqual((stats["sheets"], stats["rows"]), (3, 117))
        by_no = {s.reden_broj: s for s in Pozar2.objects.all()}
        # Checklist item 12, qry_P2_Pregled: area / losses / response / duration.
        expected = {1: (Decimal("15.5"), Decimal("850"), 22, 6.0), 2: (Decimal("162"), Decimal("9600"), 45, 55.0),
                    3: (Decimal("6"), Decimal("310"), 17, 1.9)}
        for no, (ha, zaguba, odziv, traenje) in expected.items():
            s = by_no[no]
            self.assertEqual((s.steta_vkupno()["ha"], s.steta_vkupno()["zaguba"], s.odziv_minuti, s.traenje_casovi),
                             (ha, zaguba, odziv, traenje), no)
            for grid in GRIDS:
                self.assertEqual(grid.rows(s).count(), EXPECTED_ROWS[grid.prefix])
        # qry_P2_Stat_Angazman: professional firefighters 66, special vehicles 12, helicopters 2 with 42 drops.
        from django.db.models import Sum

        from p2.models import Gasnaci
        self.assertEqual(Gasnaci.objects.filter(grupa_id=3).aggregate(t=Sum("broj_lugje"))["t"], 66)
        self.assertEqual(Vozila.objects.filter(vozilo_id=1).aggregate(t=Sum("broj"))["t"], 12)
        heli = Vozila.objects.filter(vozilo_id=7).aggregate(n=Sum("broj"), d=Sum("broj_isfrluvanja"))
        self.assertEqual((heli["n"], heli["d"]), (2, 42))
        self.assertEqual(import_p2(DEMO, log=lambda *a: None)["skipped"], 3)


class CompletenessTests(P2Base):
    """A sheet is saved only when every field that applies is filled (decision of 14.11.2026)."""

    def post(self, **overrides):
        login_fully(self.client, self.writer)
        return self.client.post("/p2/nov/", new_sheet_post(**overrides))

    def test_complete_sheet_saves(self):
        self.assertEqual(self.post().status_code, 302)

    def test_empty_fields_listed_with_tabs(self):
        response = self.post(korisnik="", meteo_cas="")
        self.assertFalse(Pozar2.objects.exists())
        self.assertEqual({"t1", "t4"} & response.context["error_tabs"], {"t1", "t4"})
        self.assertContains(response, "Листот не е зачуван: 2 полиња не се пополнети")

    def test_a_cause_is_needed_and_unknown_counts(self):
        response = self.post(prirodno="")
        self.assertIn("prirodno", response.context["form"].errors)
        self.assertEqual(self.post(prirodno="", neutvrdeno="1", pricinitel="").status_code, 302)

    def test_gasnaci_and_damage_need_a_row(self):
        response = self.post(**{"g71-0-broj_lugje": "", f"g93-{row_index('g93', kategorija=1)}-drzavni_ha": ""})
        self.assertTrue({"t5", "t6"} <= response.context["error_tabs"])
        self.assertContains(response, "Внесете барем еден ред (7.1 гасначи)")

    def test_section_10_agricultural_or_forest(self):
        response = self.post(pasista_sifra="")
        self.assertIn("namena_suma", response.context["form"].errors)
        forest = self.post(pasista_sifra="", namena_suma="2")
        self.assertIn("fitocenoza", forest.context["form"].errors)
        self.assertContains(forest, "10.2.4 структура на опожарената шума")
        ok = self.post(pasista_sifra="", namena_suma="2", fitocenoza="Fagetum", sumskostopanska_edinica="Водно",
                       vid_suma="1", **{"g1023-0-oddel": "41", f"g1024-{row_index('g1024', merka=1, starost=2)}-g1_drz": "2"})
        self.assertEqual(ok.status_code, 302)


class BurntAreaRequiredTests(P2Base):
    def test_losses_without_area_are_refused(self):
        login_fully(self.client, self.writer)
        row = row_index("g93", kategorija=1)
        response = self.client.post("/p2/nov/", new_sheet_post(**{f"g93-{row}-drzavni_ha": "0", f"g93-{row}-zaguba_000den": "50"}))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "поголема од 0")
        self.assertFalse(Pozar2.objects.exists())
