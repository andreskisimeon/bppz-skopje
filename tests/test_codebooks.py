from io import StringIO
import csv

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from accounts import roles
from codebooks.importer import DEFAULT_DIR, compare_or_import
from codebooks.models import CODEBOOK_MODELS, Opstina, P2Vozilo

from .helpers import login_fully, make_user


class CodebookImportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        compare_or_import(apply=True)

    def test_43_codebooks_same_codes_as_access(self):
        self.assertEqual(len(CODEBOOK_MODELS), 43)
        self.assertEqual(len(list(DEFAULT_DIR.glob("lkp_*.csv"))), 43)
        total = 0
        for model in CODEBOOK_MODELS:
            with open(DEFAULT_DIR / f"{model.access_table}.csv", encoding="utf-8-sig") as fh:
                expected = {(int(r["Sifra"]), r["Naziv"]) for r in csv.DictReader(fh)}
            self.assertEqual(set(model.objects.values_list("sifra", "naziv")), expected, model.access_table)
            self.assertEqual(model._meta.db_table, model.access_table.lower())
            total += len(expected)
        self.assertEqual(total, 272)

    def test_known_values(self):
        self.assertEqual(Opstina.objects.get(sifra=1).naziv, "Аеродром")
        self.assertTrue(P2Vozilo.objects.filter(naziv__icontains="Трактор").exists())

    def test_import_is_idempotent_and_check_passes(self):
        results = compare_or_import(apply=True)
        self.assertTrue(all(r.matches for r in results))
        call_command("import_codebooks", "--check", stdout=open("/dev/null", "w"))

    def test_check_detects_difference(self):
        Opstina.objects.filter(sifra=1).update(naziv="Друго")
        with self.assertRaises(CommandError):
            call_command("import_codebooks", "--check", stdout=open("/dev/null", "w"))

    def test_extra_codes_are_never_deleted(self):
        Opstina.objects.create(sifra=999, naziv="Нова")
        results = {r.model: r for r in compare_or_import(apply=True)}
        self.assertEqual(results[Opstina].extra, [999])
        self.assertTrue(Opstina.objects.filter(sifra=999).exists())


class CodebookPageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        compare_or_import(apply=True)

    def test_reader_sees_all_codebooks_without_edit_links(self):
        login_fully(self.client, make_user(roles=[roles.READ_ONLY]))
        page = self.client.get("/sifrarnici/")
        self.assertEqual(page.status_code, 200)
        for model in CODEBOOK_MODELS:
            self.assertContains(page, model.access_table)
        self.assertNotContains(page, "Уреди")
        detail = self.client.get("/sifrarnici/lkp_opstina/")
        self.assertContains(detail, "Аеродром")

    def test_user_without_role_sees_nothing(self):
        login_fully(self.client, make_user())
        self.assertNotContains(self.client.get("/sifrarnici/"), "lkp_Opstina")
        self.assertEqual(self.client.get("/sifrarnici/lkp_opstina/").status_code, 404)

    def test_admin_sees_every_codebook_in_admin(self):
        admin_user = make_user("admin", roles=[roles.ADMINISTRATOR], is_staff=True)
        login_fully(self.client, admin_user)
        index = self.client.get("/admin/")
        for model in CODEBOOK_MODELS:
            url = f"/admin/codebooks/{model._meta.model_name}/"
            self.assertContains(index, url)
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_code_cannot_be_changed_in_admin(self):
        login_fully(self.client, make_user("admin", roles=[roles.ADMINISTRATOR], is_staff=True))
        page = self.client.get("/admin/codebooks/opstina/1/change/")
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'name="sifra"')


class StartupImportKeepsAdminEditsTests(TestCase):
    """deploy/start.sh runs import_codebooks on every start; it must not undo names edited in the admin panel."""

    def test_renamed_code_survives_restart_but_missing_codes_are_added(self):
        from django.core.management import call_command

        from codebooks.models import Opstina

        compare_or_import(apply=True)
        Opstina.objects.filter(sifra=8).update(naziv="Центар (изменето)")
        Opstina.objects.filter(sifra=99).delete()
        call_command("import_codebooks", stdout=StringIO())
        self.assertEqual(Opstina.objects.get(sifra=8).naziv, "Центар (изменето)")
        self.assertTrue(Opstina.objects.filter(sifra=99).exists())
        call_command("import_codebooks", "--rename", stdout=StringIO())
        self.assertEqual(Opstina.objects.get(sifra=8).naziv, "Центар")
