"""P-1 / P-2 sheets, print, import and login: defects found in the check of 23.12.2026 stay fixed."""

import re
from decimal import Decimal
from unittest import mock, skipUnless

from django.conf import settings
from django.contrib.auth.models import Group
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, SimpleTestCase
from django.urls import reverse

from audit.models import AuditEntry
from codebooks.models import Teskotija, TipUcesnik
from core.excel import workbook_response
from core.sheetforms import plain_number
from dokumenti.models import Dokument
from p1 import access_import
from p1.models import Pozar
from p2.models import Pozar2

from .helpers import login_fully, make_user
from .test_p1 import DEMO, HAS_MDBTOOLS, SCAN, AccessImportScansTests, P1Base, form_data
from .test_p2 import new_sheet_post, row_index


class NumberTests(SimpleTestCase):
    def test_numbers_as_people_type_them(self):
        for typed, read in (("15,5", "15.5"), ("15.5", "15.5"), ("85.000", "85000"), ("1.250.000,50", "1250000.50"),
                            ("1 250 000", "1250000"), ("0.500", "0.500"), ("-5,5", "-5.5"), ("7", "7"),
                            ("1,500.50", "1,500.50"), ("1.5,3", "1.5,3"), ("абв", "абв")):  # the last three: refused
            self.assertEqual(plain_number(typed), read, typed)


class SheetTests(P1Base):
    def setUp(self):
        super().setUp()
        login_fully(self.client, self.writer)

    def test_decimal_comma_is_kept(self):
        """A type="number" box drops the comma in the browser: 15,5 was saved as 155."""
        for name in ("p1:nov", "p2:nov"):
            self.assertNotContains(self.client.get(reverse(name)), 'type="number"')
        r = self.client.post(reverse("p1:nov"), form_data(**{
            "oddalecenost_km": "2,75", "materijalna_steta_den": "85.000", "uc-0-broj_rabotni_casovi": "4,5"}))
        self.assertEqual(r.status_code, 302)
        s = Pozar.objects.get()
        self.assertEqual((s.oddalecenost_km, s.materijalna_steta_den), (Decimal("2.75"), Decimal("85000")))
        self.assertEqual(s.ucesnici.order_by("tip_ucesnik").first().broj_rabotni_casovi, Decimal("4.5"))
        self.assertContains(self.client.get(reverse("p1:uredi", args=[s.pk])), 'value="2,75"')

    def test_whole_number_with_a_comma_is_refused(self):
        r = self.client.post(reverse("p1:nov"), form_data(mlazovi_voda="2,5"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("mlazovi_voda", r.context["form"].errors)

    def test_reason_for_not_taking_part_is_not_asked_for(self):
        r = self.client.post(reverse("p1:nov"), form_data(tppe_ne_ucestvuvala=None))
        self.assertEqual(r.status_code, 302)

    def test_inactive_participant_type_not_added(self):
        TipUcesnik.objects.filter(sifra=7).update(aktiven=False)
        s = Pozar.objects.create(godina=2026, reden_broj=5)
        s.create_participant_rows()
        self.assertEqual(s.ucesnici.count(), 6)

    def test_no_drops_typed_as_zero_for_a_tractor(self):
        i = next(n for n in range(7) if n == row_index("g72", vozilo=1))
        r = self.client.post(reverse("p2:nov"), new_sheet_post(**{f"g72-{i}-broj": "1", f"g72-{i}-broj_isfrluvanja": "0"}))
        self.assertEqual(r.status_code, 302, getattr(r, "context", None))
        self.assertIsNone(Pozar2.objects.get().vozila.get(vozilo=1).broj_isfrluvanja)

    def test_control_character_does_not_break_excel(self):
        self.client.post(reverse("p1:nov"), form_data(ulica_broj="ул. А\x0bБ", napomena="а\x0bб"))
        self.assertEqual(Pozar.objects.count(), 1)
        for name in ("p1:excel", "p2:excel"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200)
        self.assertEqual(workbook_response([("Т", ["а"], [["x\x0by"]])], "t.xlsx").status_code, 200)

    def test_print(self):
        s = Pozar.objects.create(godina=2026, reden_broj=6, oddalecenost_km="2.75", ostanato_id=6, ostanato_kolicina=12,
                                 ostanato_opis="стари автомобилски гуми и отпад")
        s.teskotii.set(Teskotija.objects.all())
        page = self.client.get(reverse("p1:pecati", args=[s.pk])).content.decode()
        self.assertIn("2,75", page)
        self.assertIn("стари автомобилски гуми и отпад", page)
        many = re.search(r'<td class="b bottom many">(.*?)</td>', page, re.S).group(1)
        self.assertEqual(many.count('class="cb"'), 12)
        self.assertTrue(self.client.get(reverse("p1:pdf", args=[s.pk])).content.startswith(b"%PDF"))


class DocumentTests(P1Base):
    def setUp(self):
        super().setUp()
        login_fully(self.client, self.writer)
        self.sheet = Pozar.objects.create(godina=2026, reden_broj=1)
        self.url = f"/p1/{self.sheet.pk}/dokumenti/"

    def files(self, n, name="a.jpg"):
        return {"tip": "1", "opis": "", "datoteki": [SimpleUploadedFile(name, SCAN.read_bytes()[:2000]) for _ in range(n)]}

    def test_long_cyrillic_name_twice(self):
        for _ in range(2):
            self.assertEqual(self.client.post(self.url, self.files(1, "ж" * 118 + ".jpg")).status_code, 302)
        self.assertEqual(Dokument.objects.count(), 2)

    def test_too_many_files_is_explained(self):
        r = self.client.post(self.url, self.files(settings.DOCUMENT_MAX_FILES + 1), follow=True)
        self.assertContains(r, f"Најмногу {settings.DOCUMENT_MAX_FILES}")


class ImportTests(P1Base):
    def test_file_name_in_other_case_is_found(self):
        from pathlib import Path

        folder = Path(self.docs) / "2026" / "3"
        folder.mkdir(parents=True)
        (folder / "s.jpg").write_bytes(b"x")
        self.assertEqual(access_import._locate(r"\\SRV\TPPE\Dokumenti\2026\3\S.JPG", self.docs), folder / "s.jpg")
        self.assertIsNone(access_import._locate(r"\\SRV\TPPE\Dokumenti\2026\3\T.JPG", self.docs))

    def test_sheet_with_a_wrong_number_is_named(self):
        with mock.patch.object(access_import, "read_table",
                               lambda f, t: [{"PozarID": "77", "Godina": "2026", "RedenBroj": "12а"}] if t == "tbl_Pozar" else []):
            with self.assertRaisesMessage(ValueError, "PozarID 77"):
                access_import.import_p1("x.accdb", log=lambda *a: None)


@skipUnless(HAS_MDBTOOLS, "mdbtools not installed")
class ImportScansTests(AccessImportScansTests):
    """Runs the scan tests again and one more: a file that is not a scan does not stop the import."""

    def test_file_that_is_not_a_scan_is_skipped(self):
        from dokumenti import storage

        with mock.patch.dict(storage.ALLOWED, clear=True):
            stats = access_import.import_p1(DEMO, documents_dir=self.src, log=lambda *a: None)
        self.assertEqual((stats["sheets"], stats["documents"]), (3, 0))
        self.assertGreater(stats["documents_refused"], 0)


class LoginTests(P1Base):
    def test_saving_after_the_login_ran_out_is_explained(self):
        page = "http://testserver" + reverse("p1:nov")
        r = self.client.post(reverse("p1:nov"), {"x": "1"}, headers={"referer": page})
        self.assertRedirects(r, f"{reverse('accounts:login')}?next={reverse('p1:nov')}", fetch_redirect_response=False)
        self.assertContains(self.client.get(r.url), "Најавата истече")

    def test_returns_to_the_page_not_to_the_action(self):
        r = self.client.post("/aktivni/5/status/", {}, headers={"referer": "http://testserver/aktivni/5/"})
        self.assertTrue(r.url.endswith("?next=/aktivni/5/"))
        r = self.client.post("/aktivni/5/status/", {}, headers={"referer": "http://drugo.example/x"})
        self.assertTrue(r.url.endswith("?next=/"))

    def test_page_opened_before_a_new_login(self):
        c = Client(enforce_csrf_checks=True)
        c.force_login(self.writer)
        r = c.post(reverse("accounts:login"), {"username": "x"})
        self.assertContains(r, "копирајте го внесениот текст", status_code=403)

    def test_ping(self):
        self.assertEqual(self.client.get(reverse("core:ping")).status_code, 302)
        login_fully(self.client, self.reader)
        self.assertEqual(self.client.get(reverse("core:ping")).status_code, 204)


class AuditTests(P1Base):
    def test_role_permission_change_is_logged(self):
        g = Group.objects.get(user=self.reader)
        g.permissions.clear()
        self.assertTrue(AuditEntry.objects.filter(changes__has_key="permissions_otstraneti").exists())

    def test_impossible_year_in_the_log_filter(self):
        login_fully(self.client, make_user("glaven", is_staff=True, is_superuser=True))
        r = self.client.get("/admin/audit/auditentry/?timestamp__year=2147483648")
        self.assertRedirects(r, "/admin/audit/auditentry/")
