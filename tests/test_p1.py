import shutil
import tempfile
from datetime import datetime, timedelta
from decimal import Decimal
from pathlib import Path
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.db.models import F
from django.test import TestCase, override_settings
from django.utils import timezone

from accounts import roles
from audit.models import AuditEntry
from codebooks.importer import compare_or_import
from codebooks.models import Opstina, Teskotija, TipUcesnik
from dokumenti.models import Dokument
from p1.access_import import import_p1
from p1.models import Pozar

from p1.completeness import RULES as P1_RULES

from .helpers import complete_fields, login_fully, make_user

TZ = ZoneInfo("Europe/Skopje")
DEMO = Path(settings.BASE_DIR) / "reference/access-tppe/Demo/TPPE_Pozari_Data_DEMO.accdb"
SCAN = Path(settings.BASE_DIR) / "reference/access-tppe/Obrasci/P1_foto1.jpg"
HAS_MDBTOOLS = shutil.which("mdb-export") is not None


def dt(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=TZ)


P1_TIMES = {
    "pozar_nastanal": "2026-05-01T09:50", "prijava_primena": "2026-05-01T10:00", "dojdeno_na_mesto": "2026-05-01T10:08",
    "pozar_lokaliziran": "2026-05-01T10:30", "pozar_likvidiran": "2026-05-01T11:00",
    "intervencija_zavrsena": "2026-05-01T11:30",
}


def complete_p1():
    """Every field the completeness rules require (p1/completeness.py), with valid values."""
    data = complete_fields(Pozar, P1_RULES, P1_TIMES)
    data.update({"polozba": "1", "stepen_ostetuvanje": "1"})  # section 4 is answered as a building (Iа)
    return data


def form_data(**overrides):
    """A valid, complete POST for a new sheet, as the browser sends it."""
    data = {
        **complete_p1(),
        "reden_broj": "1", "godina": "2026", "ulica_broj": "ул. Тест 1", "opstina": "8",
        "uc-TOTAL_FORMS": "7", "uc-INITIAL_FORMS": "0", "uc-MIN_NUM_FORMS": "0", "uc-MAX_NUM_FORMS": "7",
        "uc-0-broj_ucesnici": "1",
    }
    for i, tip in enumerate(TipUcesnik.objects.order_by("sifra")):
        data[f"uc-{i}-tip_ucesnik"] = str(tip.pk)
    data.update(overrides)
    return {k: v for k, v in data.items() if v is not None}


class P1Base(TestCase):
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


class ModelRuleTests(P1Base):
    def test_unique_year_and_number(self):
        Pozar.objects.create(godina=2026, reden_broj=1)
        Pozar.objects.create(godina=2025, reden_broj=1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            Pozar.objects.create(godina=2026, reden_broj=1)

    def test_database_refuses_wrong_time_order(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Pozar.objects.create(godina=2026, reden_broj=1, prijava_primena=dt("2026-01-01 10:00"),
                                 dojdeno_na_mesto=dt("2026-01-01 09:00"))

    def test_database_refuses_negative_values(self):
        for field in ("materijalna_steta_den", "voda_l", "mlazovi_voda"):
            with self.assertRaises(IntegrityError, msg=field), transaction.atomic():
                Pozar.objects.filter(pk=Pozar.objects.create(godina=2026, reden_broj=9).pk).update(**{field: -1})

    def test_year_range(self):
        with self.assertRaises(ValidationError):
            Pozar(godina=1980, reden_broj=1).full_clean()

    def test_next_number_per_year(self):
        self.assertEqual(Pozar.next_number(2026), 1)
        Pozar.objects.create(godina=2026, reden_broj=7)
        Pozar.objects.create(godina=2025, reden_broj=30)
        self.assertEqual(Pozar.next_number(2026), 8)

    def test_codebook_in_use_cannot_be_deleted(self):
        from django.db.models import ProtectedError

        Pozar.objects.create(godina=2026, reden_broj=1, opstina_id=8)
        with self.assertRaises(ProtectedError):
            Opstina.objects.get(sifra=8).delete()

    def test_participant_rows(self):
        sheet = Pozar.objects.create(godina=2026, reden_broj=1)
        sheet.create_participant_rows()
        sheet.create_participant_rows()  # idempotent
        self.assertEqual(sheet.ucesnici.count(), 7)


class NewSheetTests(P1Base):
    def test_number_prefilled_with_next(self):
        Pozar.objects.create(godina=timezone.localdate().year, reden_broj=3)
        login_fully(self.client, self.writer)
        page = self.client.get("/p1/nov/")
        self.assertEqual(page.context["form"]["reden_broj"].value(), 4)

    def test_save_creates_seven_participant_rows(self):
        login_fully(self.client, self.writer)
        data = form_data(**{"uc-0-broj_pp_vozila": "2", "uc-0-broj_ucesnici": "6", "uc-0-broj_rabotni_casovi": "6"},
                         teskotii=["2", "5"])
        response = self.client.post("/p1/nov/", data)
        sheet = Pozar.objects.get(godina=2026, reden_broj=1)
        self.assertRedirects(response, f"/p1/{sheet.pk}/#t1", fetch_redirect_response=False)
        self.assertEqual(sheet.ucesnici.count(), 7)
        row = sheet.ucesnici.get(tip_ucesnik_id=1)
        self.assertEqual((row.broj_pp_vozila, row.broj_ucesnici, row.broj_rabotni_casovi), (2, 6, Decimal("6")))
        self.assertEqual(sorted(sheet.teskotii.values_list("sifra", flat=True)), [2, 5])
        self.assertEqual(sheet.created_by, self.writer)
        self.assertEqual(sheet.odziv_minuti, 8)
        self.assertTrue(AuditEntry.objects.filter(action="create", object_id=str(sheet.pk), user=self.writer,
                                                  content_type__model="pozar").exists())

    def test_wrong_time_order_rejected_on_the_field(self):
        login_fully(self.client, self.writer)
        response = self.client.post("/p1/nov/", form_data(dojdeno_na_mesto="2026-05-01T09:00"))
        self.assertEqual(response.status_code, 200)
        self.assertIn("dojdeno_na_mesto", response.context["form"].errors)
        self.assertIn("t3", response.context["error_tabs"])
        self.assertContains(response, "мора да одат по ред")
        self.assertFalse(Pozar.objects.exists())

    def test_fire_cannot_start_after_report(self):
        login_fully(self.client, self.writer)
        response = self.client.post("/p1/nov/", form_data(pozar_nastanal="2026-05-01T11:00"))
        self.assertIn("prijava_primena", response.context["form"].errors)

    def test_duplicate_number_rejected(self):
        Pozar.objects.create(godina=2026, reden_broj=1)
        login_fully(self.client, self.writer)
        response = self.client.post("/p1/nov/", form_data())
        self.assertContains(response, "Веќе постои лист П-1 со овој реден број")
        self.assertEqual(Pozar.objects.count(), 1)

    def test_negative_value_rejected(self):
        login_fully(self.client, self.writer)
        response = self.client.post("/p1/nov/", form_data(voda_l="-5", **{"uc-0-broj_ucesnici": "-1"}))
        self.assertEqual(response.status_code, 200)
        self.assertIn("voda_l", response.context["form"].errors)
        self.assertTrue(response.context["formset"].total_error_count())

    def test_area_only_when_yes(self):
        login_fully(self.client, self.writer)
        response = self.client.post("/p1/nov/", form_data(sirenje_vo_sektor="2", sirenje_vo_sektor_m2="40"))
        self.assertIn("sirenje_vo_sektor_m2", response.context["form"].errors)

    def test_inactive_codes_not_offered_for_new_sheets(self):
        Opstina.objects.filter(sifra=99).update(aktiven=False)
        login_fully(self.client, self.writer)
        choices = [c[0].value for c in self.client.get("/p1/nov/").context["form"].fields["opstina"].choices if c[0]]
        self.assertNotIn(99, choices)
        self.assertIn(8, choices)


class EditSheetTests(P1Base):
    def setUp(self):
        super().setUp()
        self.sheet = Pozar.objects.create(godina=2026, reden_broj=5, opstina_id=99)
        self.sheet.create_participant_rows()
        Opstina.objects.filter(sifra=99).update(aktiven=False)

    def edit_data(self, **overrides):
        page = self.client.get(f"/p1/{self.sheet.pk}/")
        form, formset = page.context["form"], page.context["formset"]
        data = {**complete_p1(), "loaded_version": form["loaded_version"].value(), "reden_broj": "5", "godina": "2026",
                "opstina": "99", "uc-0-broj_ucesnici": "1"}
        data.update({f"uc-{k}": v for k, v in [("TOTAL_FORMS", "7"), ("INITIAL_FORMS", "7"), ("MIN_NUM_FORMS", "0"), ("MAX_NUM_FORMS", "7")]})
        for i, f in enumerate(formset.forms):
            data[f"uc-{i}-id"] = str(f.instance.pk)
            data[f"uc-{i}-pozar"] = str(self.sheet.pk)
        data.update(overrides)
        return data

    def test_edit_keeps_inactive_code_and_logs_diff(self):
        login_fully(self.client, self.writer)
        response = self.client.post(f"/p1/{self.sheet.pk}/", self.edit_data(ulica_broj="Нова 5", **{"uc-2-broj_ucesnici": "3"}))
        self.assertEqual(response.status_code, 302)
        self.sheet.refresh_from_db()
        self.assertEqual((self.sheet.ulica_broj, self.sheet.opstina_id), ("Нова 5", 99))
        self.assertEqual(self.sheet.ucesnici.get(tip_ucesnik_id=3).broj_ucesnici, 3)
        entry = AuditEntry.objects.filter(action="update", content_type__model="pozar", object_id=str(self.sheet.pk)).latest("id")
        self.assertEqual(entry.changes["ulica_broj"], ["", "Нова 5"])
        self.assertEqual(entry.user, self.writer)

    def test_participant_type_cannot_be_changed(self):
        login_fully(self.client, self.writer)
        self.client.post(f"/p1/{self.sheet.pk}/", self.edit_data(**{"uc-0-tip_ucesnik": "5"}))
        self.assertEqual(sorted(self.sheet.ucesnici.values_list("tip_ucesnik_id", flat=True)), [1, 2, 3, 4, 5, 6, 7])

    def test_rows_cannot_be_added(self):
        login_fully(self.client, self.writer)
        data = self.edit_data(**{"uc-TOTAL_FORMS": "8", "uc-7-broj_ucesnici": "1", "uc-7-tip_ucesnik": "1"})
        response = self.client.post(f"/p1/{self.sheet.pk}/", data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.sheet.ucesnici.count(), 7)

    def test_concurrent_edit_detected(self):
        login_fully(self.client, self.writer)
        data = self.edit_data(ulica_broj="Прва")
        Pozar.objects.filter(pk=self.sheet.pk).update(ulica_broj="Друг корисник", updated_at=timezone.now())
        response = self.client.post(f"/p1/{self.sheet.pk}/", data)
        self.assertContains(response, "изменет од друг корисник")
        self.sheet.refresh_from_db()
        self.assertEqual(self.sheet.ulica_broj, "Друг корисник")

    def test_reader_sees_but_cannot_change(self):
        login_fully(self.client, self.reader)
        page = self.client.get(f"/p1/{self.sheet.pk}/")
        self.assertEqual(page.status_code, 200)
        self.assertTrue(page.context["read_only"])
        self.assertNotContains(page, 'name="save"')
        self.assertTrue(AuditEntry.objects.filter(action="view", user=self.reader, object_id=str(self.sheet.pk)).exists())
        self.assertEqual(self.client.post(f"/p1/{self.sheet.pk}/", {"ulica_broj": "x"}).status_code, 403)
        self.assertEqual(self.client.get("/p1/nov/").status_code, 403)

    def test_only_admin_deletes(self):
        login_fully(self.client, self.writer)
        self.assertEqual(self.client.post(f"/p1/{self.sheet.pk}/izbrisi/").status_code, 403)
        login_fully(self.client, self.admin)
        self.client.post(f"/p1/{self.sheet.pk}/izbrisi/")
        self.assertFalse(Pozar.objects.exists())
        self.assertTrue(AuditEntry.objects.filter(action="delete", content_type__model="pozar").exists())

    def test_user_without_role_gets_403(self):
        login_fully(self.client, make_user("nikoj"))
        self.assertEqual(self.client.get("/p1/").status_code, 403)
        self.assertEqual(self.client.get(f"/p1/{self.sheet.pk}/").status_code, 403)


class ListTests(P1Base):
    def setUp(self):
        super().setUp()
        self.a = Pozar.objects.create(godina=2026, reden_broj=1, opstina_id=8, ulica_broj="Партизанска 12",
                                      pozar_nastanal=dt("2026-01-14 21:05"))
        self.b = Pozar.objects.create(godina=2026, reden_broj=2, opstina_id=1, pozar_nastanal=dt("2026-03-02 08:30"))
        Pozar.objects.create(godina=2025, reden_broj=1)
        login_fully(self.client, self.reader)

    def rows(self, query=""):
        return list(self.client.get("/p1/" + query).context["page"])

    def test_filters(self):
        self.assertEqual(len(self.rows()), 3)
        self.assertEqual(self.rows("?godina=2026"), [self.b, self.a])
        self.assertEqual(self.rows("?opstina=8"), [self.a])
        self.assertEqual(self.rows("?q=партизанска"), [self.a])
        self.assertEqual(self.rows("?od=2026-02-01&do=2026-03-31"), [self.b])

    def test_exact_number_opens_sheet(self):
        self.assertRedirects(self.client.get("/p1/?godina=2026&broj=2"), f"/p1/{self.b.pk}/")

    def test_without_document_filter(self):
        Dokument.objects.create(pozar=self.a, ime_datoteka="x.pdf", pateka="2026/1/x.pdf")
        self.assertNotIn(self.a, self.rows("?bez_dokument=1"))
        self.assertIn(self.b, self.rows("?bez_dokument=1"))


class DocumentTests(P1Base):
    def setUp(self):
        super().setUp()
        self.sheet = Pozar.objects.create(godina=2026, reden_broj=3)

    def upload(self, name, content, **extra):
        f = SimpleUploadedFile(name, content)
        return self.client.post(f"/p1/{self.sheet.pk}/dokumenti/", {"datoteki": [f], "tip": "1", "opis": "", **extra})

    def test_upload_copies_into_year_number_folder_and_opens(self):
        login_fully(self.client, self.writer)
        self.upload("P1_foto1.jpg", SCAN.read_bytes())
        doc = Dokument.objects.get()
        self.assertEqual(doc.pateka, "2026/3/P1_foto1.jpg")
        self.assertTrue((Path(self.docs) / "2026/3/P1_foto1.jpg").is_file())
        self.assertEqual(doc.tip.naziv, "Скениран лист П-1")
        self.assertEqual(doc.created_by, self.writer)
        response = self.client.get(f"/dokumenti/{doc.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertIn("inline", response["Content-Disposition"])
        self.assertEqual(b"".join(response.streaming_content), SCAN.read_bytes())
        self.assertTrue(AuditEntry.objects.filter(action="view", content_type__model="dokument").exists())

    def test_same_name_does_not_overwrite(self):
        login_fully(self.client, self.writer)
        self.upload("a.png", b"\x89PNG\r\n\x1a\nfirst")
        self.upload("a.png", b"\x89PNG\r\n\x1a\nsecond")
        self.assertEqual(Dokument.objects.count(), 2)
        self.assertEqual(len({d.pateka for d in Dokument.objects.all()}), 2)

    def test_rejects_wrong_type_and_fake_content(self):
        login_fully(self.client, self.writer)
        self.upload("x.exe", b"MZ....")
        self.upload("fake.pdf", b"<html>not a pdf</html>")
        self.assertFalse(Dokument.objects.exists())

    def test_path_tricks_in_name_are_neutralised(self):
        login_fully(self.client, self.writer)
        self.upload("../../evil.pdf", b"%PDF-1.4 test")
        doc = Dokument.objects.get()
        self.assertEqual(doc.pateka, "2026/3/evil.pdf")

    def test_reader_can_open_but_not_upload_or_delete(self):
        login_fully(self.client, self.writer)
        self.upload("a.pdf", b"%PDF-1.4 x")
        doc = Dokument.objects.get()
        login_fully(self.client, self.reader)
        self.assertEqual(self.client.get(f"/dokumenti/{doc.pk}/").status_code, 200)
        self.assertEqual(self.upload("b.pdf", b"%PDF-1.4 y").status_code, 403)
        self.assertEqual(self.client.post(f"/dokumenti/{doc.pk}/izbrisi/").status_code, 403)

    def test_admin_delete_removes_file(self):
        login_fully(self.client, self.writer)
        self.upload("a.pdf", b"%PDF-1.4 x")
        doc = Dokument.objects.get()
        login_fully(self.client, self.admin)
        self.client.post(f"/dokumenti/{doc.pk}/izbrisi/")
        self.assertFalse(Dokument.objects.exists())
        self.assertFalse((Path(self.docs) / doc.pateka).exists())

    def test_no_role_cannot_open(self):
        login_fully(self.client, self.writer)
        self.upload("a.pdf", b"%PDF-1.4 x")
        login_fully(self.client, make_user("nikoj"))
        self.assertEqual(self.client.get(f"/dokumenti/{Dokument.objects.get().pk}/").status_code, 404)


class PrintTests(P1Base):
    def setUp(self):
        super().setUp()
        self.sheet = Pozar.objects.create(godina=2026, reden_broj=3, opstina_id=15, materijalna_steta_den=Decimal("1250000"),
                                          komandir_na_ceta="Петар Петровски")
        self.sheet.create_participant_rows()
        self.sheet.teskotii.add(Teskotija.objects.get(sifra=5))
        login_fully(self.client, self.reader)

    def test_print_page(self):
        page = self.client.get(f"/p1/{self.sheet.pk}/pecati/")
        self.assertEqual(page.status_code, 200)
        # Paper layout: every printed choice is listed; the chosen codes are in the boxes (with a hidden full value).
        for text in ["ПОЖАР П-1", "3/2026", "Сопиште", "1.250.000", "недоволно вода - 5", "Петар Петровски",
                     "Професионална ТППЕ", '<span class="sr">15</span>', '<span class="sr">05</span>']:
            self.assertContains(page, text)
        for bad in ["#Error", "#Name?", "None"]:
            self.assertNotContains(page, bad)

    def test_pdf(self):
        response = self.client.get(f"/p1/{self.sheet.pk}/pdf/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/pdf")
        self.assertTrue(response.content.startswith(b"%PDF-"))
        self.assertTrue(AuditEntry.objects.filter(action="export", object_id=str(self.sheet.pk)).exists())


class AccessImportTests(P1Base):
    def test_demo_import(self):
        if not HAS_MDBTOOLS:
            self.skipTest("mdbtools not installed")
        stats = import_p1(DEMO, log=lambda *a: None)
        self.assertEqual((stats["sheets"], stats["participants"]), (3, 21))
        by_no = {s.reden_broj: s for s in Pozar.objects.filter(godina=2026)}
        self.assertEqual(sorted(by_no), [1, 2, 3])
        expected = {1: ("Центар", 85000, 8), 2: ("Аеродром", 420000, 7), 3: ("Сопиште", 1250000, 14)}
        for no, (opstina, steta, odziv) in expected.items():
            s = by_no[no]
            self.assertEqual((s.opstina.naziv, s.materijalna_steta_den, s.odziv_minuti), (opstina, steta, odziv))
            self.assertEqual(s.ucesnici.count(), 7)
        self.assertEqual(by_no[1].pozar_nastanal, dt("2026-01-14 21:05"))
        self.assertEqual(by_no[3].ucesnici.get(tip_ucesnik_id=1).broj_ucesnici, 14)
        # Running again changes nothing.
        self.assertEqual(import_p1(DEMO, log=lambda *a: None)["skipped"], 3)


class AccessImportScansTests(P1Base):
    """Scans copied by the Access import: a dry run copies nothing, a failed import leaves nothing behind."""

    def setUp(self):
        super().setUp()
        if not HAS_MDBTOOLS:
            self.skipTest("mdbtools not installed")
        import p1.access_import as imp

        self.src = Path(tempfile.mkdtemp())
        (self.src / "2026" / "1").mkdir(parents=True)
        shutil.copy(SCAN, self.src / "2026" / "1" / "P1_foto1.jpg")
        real = imp.read_table
        first = real(DEMO, "tbl_Pozar")[0]["PozarID"]

        def read_table(accdb, table):
            if table == "tbl_Dokument":
                return [{"PozarID": first, "P2ID": "", "TipDokumentSifra": "1", "Opis": "",
                         "PatekaDatoteka": r"\\SERVER\TPPE\Dokumenti\2026\1\P1_foto1.jpg"}]
            return real(accdb, table)

        from unittest import mock

        self.patch = mock.patch.object(imp, "read_table", read_table)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        shutil.rmtree(self.src, ignore_errors=True)
        super().tearDown()

    def files(self):
        return [p for p in Path(self.docs).rglob("*") if p.is_file()]

    def test_dry_run_copies_nothing(self):
        stats = import_p1(DEMO, documents_dir=self.src, dry_run=True, log=lambda *a: None)
        self.assertEqual(stats["documents"], 1)
        self.assertEqual(self.files(), [])
        self.assertFalse(Pozar.objects.exists())

    def test_real_run_copies_the_scan(self):
        stats = import_p1(DEMO, documents_dir=self.src, log=lambda *a: None)
        self.assertEqual(stats["documents"], 1)
        self.assertEqual([p.name for p in self.files()], ["P1_foto1.jpg"])

    def test_rerun_brings_missing_scans_once_and_never_onto_another_fire(self):
        import_p1(DEMO, log=lambda *a: None)  # first run without the scans folder
        stats = import_p1(DEMO, documents_dir=self.src, log=lambda *a: None)  # path fixed: scan comes in
        self.assertEqual((stats["skipped"], stats["documents"]), (3, 1))
        again = import_p1(DEMO, documents_dir=self.src, log=lambda *a: None)
        self.assertEqual((again["documents"], again["documents_already_there"]), (0, 1))
        self.assertEqual(Dokument.objects.count(), 1)
        # A different fire under the same number on the web: its scans are not attached.
        Dokument.objects.all().delete()
        Pozar.objects.update(pozar_nastanal=F("pozar_nastanal") - timedelta(days=1))
        other = import_p1(DEMO, documents_dir=self.src, log=lambda *a: None)
        self.assertEqual((other["documents"], other["documents_of_skipped_sheets"]), (0, 1))

    def test_failed_import_removes_copied_scans(self):
        from unittest import mock

        with mock.patch("dokumenti.models.Dokument.objects.create", side_effect=RuntimeError("boom")), \
                self.assertRaises(RuntimeError):
            import_p1(DEMO, documents_dir=self.src, log=lambda *a: None)
        self.assertEqual(self.files(), [])
        self.assertFalse(Pozar.objects.exists())


@override_settings(DOCUMENTS_IN_DATABASE=True)
class DocumentsInDatabaseTests(P1Base):
    """Free Render demo: the disk is wiped on restart, so a copy of every file is kept in the database."""

    def setUp(self):
        super().setUp()
        self.sheet = Pozar.objects.create(godina=2026, reden_broj=4)

    def test_file_survives_a_wiped_disk_and_delete_removes_the_copy(self):
        from dokumenti.models import SodrzinaDokument

        login_fully(self.client, self.writer)
        content = SCAN.read_bytes()
        self.client.post(f"/p1/{self.sheet.pk}/dokumenti/",
                         {"datoteki": [SimpleUploadedFile("scan.jpg", content)], "tip": "1", "opis": ""})
        doc = Dokument.objects.get()
        self.assertEqual(bytes(SodrzinaDokument.objects.get(pateka=doc.pateka).sodrzina), content)

        shutil.rmtree(self.docs)  # what a Render restart does
        response = self.client.get(f"/dokumenti/{doc.pk}/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(b"".join(response.streaming_content), content)

        login_fully(self.client, self.admin)
        self.client.post(f"/dokumenti/{doc.pk}/izbrisi/")
        self.assertFalse(SodrzinaDokument.objects.exists())
        self.assertFalse((Path(self.docs) / doc.pateka).exists())

    def test_deleting_the_sheet_removes_the_copies(self):
        from dokumenti.models import SodrzinaDokument

        login_fully(self.client, self.writer)
        self.client.post(f"/p1/{self.sheet.pk}/dokumenti/",
                         {"datoteki": [SimpleUploadedFile("a.pdf", b"%PDF-1.4 x")], "tip": "1", "opis": ""})
        login_fully(self.client, self.admin)
        self.client.post(f"/p1/{self.sheet.pk}/izbrisi/")
        self.assertFalse(SodrzinaDokument.objects.exists())


class DocumentsOnDiskOnlyTests(P1Base):
    def test_no_database_copy_outside_the_demo(self):
        from dokumenti.models import SodrzinaDokument

        sheet = Pozar.objects.create(godina=2026, reden_broj=5)
        login_fully(self.client, self.writer)
        self.client.post(f"/p1/{sheet.pk}/dokumenti/",
                         {"datoteki": [SimpleUploadedFile("a.pdf", b"%PDF-1.4 x")], "tip": "1", "opis": ""})
        self.assertTrue(Dokument.objects.exists())
        self.assertFalse(SodrzinaDokument.objects.exists())


class CompletenessTests(P1Base):
    """A sheet is saved only when every field that applies is filled (decision of 14.11.2026)."""

    def post(self, **overrides):
        login_fully(self.client, self.writer)
        return self.client.post("/p1/nov/", form_data(**overrides))

    def test_complete_sheet_saves(self):
        self.assertEqual(self.post().status_code, 302)

    def test_empty_field_blocks_save_and_is_listed(self):
        response = self.post(oddalecenost_km="", klasa="")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(Pozar.objects.exists())
        errors = response.context["form"].errors
        self.assertIn("oddalecenost_km", errors)
        self.assertIn("klasa", errors)
        self.assertEqual({"t1", "t4"} & response.context["error_tabs"], {"t1", "t4"})
        self.assertContains(response, "Листот не е зачуван: 2 полиња не се пополнети")
        self.assertContains(response, 'data-goto-tab="t4"')

    def test_zero_counts_as_filled(self):
        self.assertEqual(self.post(poginati_pozarnikari="0", voda_l="0").status_code, 302)

    def test_one_of_object_vehicle_or_other(self):
        response = self.post(gradezen_objekt="", polozba="", stepen_ostetuvanje="")
        errors = response.context["form"].errors
        for name in ("gradezen_objekt", "soobrakjajno_sredstvo", "ostanato"):
            self.assertIn("барем едно од", errors[name][0])
        self.assertEqual(self.post(gradezen_objekt="", polozba="", stepen_ostetuvanje="",
                                   soobrakjajno_sredstvo="1").status_code, 302)

    def test_building_needs_its_details(self):
        response = self.post(polozba="")
        self.assertIn("polozba", response.context["form"].errors)

    def test_area_required_when_fire_spread(self):
        response = self.post(sirenje_vo_sektor="1")
        self.assertIn("sirenje_vo_sektor_m2", response.context["form"].errors)
        self.assertEqual(self.post(sirenje_vo_sektor="1", sirenje_vo_sektor_m2="40").status_code, 302)

    def test_optional_fields_stay_optional(self):
        self.assertEqual(self.post(napomena="", ostetena_oprema="", ostanato_opis="", komandir_na_ceta="",
                                   komandant="").status_code, 302)

    def test_at_least_one_participant(self):
        response = self.post(**{"uc-0-broj_ucesnici": ""})
        self.assertIn("t5", response.context["error_tabs"])
        self.assertContains(response, "Внесете барем еден ред")
        self.assertFalse(Pozar.objects.exists())

    def test_old_incomplete_sheet_must_be_completed_on_edit(self):
        sheet = Pozar.objects.create(godina=2026, reden_broj=9)
        sheet.create_participant_rows()
        login_fully(self.client, self.writer)
        page = self.client.get(f"/p1/{sheet.pk}/")
        response = self.client.post(f"/p1/{sheet.pk}/", {
            "loaded_version": page.context["form"]["loaded_version"].value(), "reden_broj": "9", "godina": "2026",
            "uc-TOTAL_FORMS": "7", "uc-INITIAL_FORMS": "7", "uc-MIN_NUM_FORMS": "0", "uc-MAX_NUM_FORMS": "7",
            **{f"uc-{i}-id": str(f.instance.pk) for i, f in enumerate(page.context["formset"].forms)},
        })
        self.assertEqual(response.status_code, 200)
        self.assertGreater(len(response.context["missing_required"]), 30)


class AuditFollowUpTests(P1Base):
    def test_upload_needs_the_right_to_see_p1_sheets(self):
        from django.contrib.auth.models import Permission

        sheet = Pozar.objects.create(godina=2026, reden_broj=7)
        user = make_user("samo-dok")
        user.user_permissions.add(Permission.objects.get(codename="add_dokument"))
        login_fully(self.client, user)
        f = SimpleUploadedFile("a.pdf", b"%PDF-1.4 x")
        self.assertEqual(self.client.post(f"/p1/{sheet.pk}/dokumenti/", {"datoteki": [f], "tip": "1"}).status_code, 403)
        self.assertFalse(Dokument.objects.exists())

    def test_half_written_file_is_removed(self):
        from dokumenti import storage

        class Broken(SimpleUploadedFile):
            def chunks(self, chunk_size=None):
                yield b"%PDF-1.4 first part"
                raise OSError("disk full")

        with self.assertRaises(OSError):
            storage.save(Broken("x.pdf", b""), storage.folder_for("", 2026, 1))
        self.assertEqual([p for p in Path(self.docs).rglob("*") if p.is_file()], [])

    def test_number_locked_once_a_scan_is_attached(self):
        login_fully(self.client, self.writer)
        self.client.post("/p1/nov/", form_data())
        sheet = Pozar.objects.get()
        self.client.post(f"/p1/{sheet.pk}/dokumenti/", {"datoteki": [SimpleUploadedFile("a.pdf", b"%PDF-1.4 x")], "tip": "1"})
        page = self.client.get(f"/p1/{sheet.pk}/")
        self.assertTrue(page.context["form"].fields["reden_broj"].disabled)
        self.assertContains(page, "листот има прикачени скенови")

    def test_new_sheet_returns_to_the_open_tab(self):
        login_fully(self.client, self.writer)
        response = self.client.post("/p1/nov/", form_data(_tab="t4"))
        self.assertTrue(response["Location"].endswith("#t4"))
