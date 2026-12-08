"""One test per problem found in the code audit of 2026-12-08 (shifts, staff import, active fires)."""

from datetime import date, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts import roles
from aktivni.models import AktivenPozar
from smeni import days
from smeni.models import Otsustvo, Vraboten, VoSmena, Zamena
from smeni.raspored import month_report, shift_on
from smeni.staff_import import StaffImportError, import_staff

from .helpers import login_fully, make_user
from .test_aktivni import FireBase, fire, post_data
from .test_staff_import import xlsx

D = date(2026, 12, 1)


def listed(v, y=2026, m=12):
    return {s for s in (1, 2, 3, 4) for r in month_report(y, m, smena=s)["rows"] if r.employee == v}


class StaffImportFixes(TestCase):
    def test_file_without_shift_column_keeps_shifts(self):
        v = Vraboten.objects.create(ime="Ана", prezime="Прва", smena_id=2)
        import_staff(xlsx(["Ана", "Прва", "070"], head=["Име", "Презиме", "Телефон"]), D)
        v.refresh_from_db()
        self.assertEqual((v.smena_id, v.telefon, VoSmena.objects.count()), (2, "070", 0))

    def test_badge_row_never_takes_over_someone_with_another_badge(self):
        old = Vraboten.objects.create(sluzben_broj="100", ime="Петар", prezime="Петровски", smena_id=1)
        import_staff(xlsx(["200", "Петар", "Петровски", 2], head=["Службен број", "Име", "Презиме", "Смена"]), D)
        old.refresh_from_db()
        self.assertEqual((old.sluzben_broj, old.smena_id, Vraboten.objects.count()), ("100", 1, 2))

    def test_same_person_twice_in_file_is_an_error(self):
        Vraboten.objects.create(sluzben_broj="100", ime="Петар", prezime="Петровски", smena_id=1)
        bad = xlsx(["100", "Петар", "Петровски", 1], ["", "Петар", "Петровски", 2],
                   head=["Службен број", "Име", "Презиме", "Смена"])
        with self.assertRaises(StaffImportError):
            import_staff(bad, D)

    def test_row_number_column_is_not_a_badge(self):
        import_staff(xlsx([1, "Ана", "Прва", 1], head=["Број", "Име", "Презиме", "Смена"]), D)
        self.assertIsNone(Vraboten.objects.get().sluzben_broj)


class ShiftHistoryFixes(TestCase):
    def setUp(self):
        self.a = Vraboten.objects.create(ime="Ана", prezime="Прва", smena_id=1)
        self.b = Vraboten.objects.create(ime="Борис", prezime="Втор", smena_id=2)

    def test_leaving_the_shifts_mid_month_keeps_the_month(self):
        days.set_shift(self.a, None, date(2026, 12, 15))
        self.assertEqual(listed(self.a), {1})
        self.assertEqual(listed(self.a, 2027, 1), set())

    def test_change_replaces_later_changes(self):
        days.set_shift(self.a, 3, date(2026, 12, 1))
        days.set_shift(self.a, 2, date(2026, 11, 20))  # "from 20.11 on, shift 2"
        self.a.refresh_from_db()
        self.assertEqual((self.a.smena_id, shift_on(self.a, date(2026, 12, 5)), shift_on(self.a, date(2026, 11, 19))),
                         (2, 2, 1))

    def test_form_corrects_the_date_and_refuses_the_future(self):
        days.set_shift(self.a, 3, date(2026, 12, 1))
        login_fully(self.client, make_user("k", roles=[roles.COMMANDER]))
        data = {"ime": "Ана", "prezime": "Прва", "smena": 3, "veroispoved": "Православна", "nacionalnost": "Македонец",
                "redosled": 0, "aktiven": "on"}
        url = reverse("smeni:vraboten_uredi", args=[self.a.pk])
        self.assertEqual(self.client.post(url, dict(data, smena_od="15.11.2026")).status_code, 302)
        self.assertEqual(shift_on(self.a, date(2026, 11, 20)), 3)
        future = (timezone.localdate() + timedelta(days=10)).strftime("%d.%m.%Y")
        self.assertEqual(self.client.post(url, dict(data, smena=1, smena_od=future)).status_code, 200)
        self.a.refresh_from_db()
        self.assertEqual(self.a.smena_id, 3)

    def test_permanent_swap_uses_the_shift_on_its_date_and_no_future(self):
        days.set_shift(self.a, 3, date(2026, 12, 1))  # A: shift 1 until 30.11, then 3
        days.swap(self.a, self.b, "trajna", date(2026, 11, 10), "")
        self.assertEqual(Zamena.objects.get().smena_prv, 1)
        with self.assertRaises(days.SwapError):
            days.swap(self.a, self.b, "trajna", timezone.localdate() + timedelta(days=3), "")

    def test_double_submitted_swap_is_refused(self):
        d = date(2026, 11, 2)  # shift 1 day, shift 2 night
        days.swap(self.a, self.b, "den", d, "")
        with self.assertRaises(days.SwapError):
            days.swap(self.a, self.b, "den", d, "")
        self.assertEqual((days.value_on(self.a, d), Zamena.objects.count()), ("N", 1))


class PagesWithoutShiftOrBadge(TestCase):
    def test_commander_sees_absences_of_staff_without_shift_and_no_none_labels(self):
        v = Vraboten.objects.create(ime="Цане", prezime="Трет", smena=None)
        Otsustvo.objects.create(vraboten=v, vid="GO", od=date(2026, 11, 2), do=date(2026, 11, 3))
        Vraboten.objects.create(ime="Ана", prezime="Прва", smena_id=1)
        login_fully(self.client, make_user("k", roles=[roles.COMMANDER]))
        self.assertContains(self.client.get(reverse("smeni:otsustva")), "Трет")
        form = self.client.get(reverse("smeni:zameni"))
        self.assertContains(form, "Прва Ана (—, смена 1)")
        self.assertNotContains(form, "None")

    def test_day_view_shows_no_names_to_data_entry_user_with_a_shift(self):
        Vraboten.objects.create(ime="Ана", prezime="Прва", smena_id=1)
        login_fully(self.client, make_user("v", roles=[roles.DATA_ENTRY], smena_id=1))
        r = self.client.get(reverse("smeni:den"), {"datum": "2026-11-02"})
        self.assertEqual(r.status_code, 200)
        self.assertNotContains(r, "Прва")


class FireFixes(FireBase):
    def setUp(self):
        login_fully(self.client, self.leader)

    def test_stale_edit_does_not_undo_a_status_click(self):
        f = fire()
        form = self.client.get(reverse("aktivni:uredi", args=[f.pk]))
        version = form.context["form"]["loaded_version"].value()
        self.client.post(reverse("aktivni:status", args=[f.pk]), {"status": "likvidiran"})
        r = self.client.post(reverse("aktivni:uredi", args=[f.pk]), post_data(loaded_version=version))
        self.assertEqual(r.status_code, 200)
        f.refresh_from_db()
        self.assertIsNotNone(f.likvidiran)

    def test_status_with_report_time_slightly_ahead(self):
        f = fire(prijaven=timezone.now() + timedelta(minutes=3))
        r = self.client.post(reverse("aktivni:status", args=[f.pk]), {"status": "likvidiran"})
        self.assertEqual(r.status_code, 302)
        f.refresh_from_db()
        self.assertGreaterEqual(f.likvidiran, f.prijaven)
        self.assertEqual(AktivenPozar.objects.count(), 1)


class SmallerFixes(TestCase):
    def test_role_changes_are_in_the_activity_log(self):
        from django.contrib.auth.models import Group

        from audit.models import AuditEntry

        u = make_user("marko")
        u.groups.add(Group.objects.get(name=roles.COMMANDER))
        u.groups.clear()
        entries = AuditEntry.objects.filter(object_id=str(u.pk), action=AuditEntry.Action.UPDATE)
        self.assertTrue(entries.filter(changes__groups_dodadeni=[roles.COMMANDER]).exists())
        self.assertTrue(entries.filter(changes__groups_otstraneti=[roles.COMMANDER]).exists())

    def test_phone_code_with_a_space(self):
        from accounts.forms import TokenForm

        self.assertEqual(TokenForm({"token": "123 456"}).is_valid(), True)
        self.assertEqual(TokenForm({"token": "12 345"}).is_valid(), False)

    def test_upload_never_removes_a_file_that_appeared_meanwhile(self):
        import tempfile
        from pathlib import Path
        from unittest import mock

        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.test import override_settings

        from dokumenti import storage

        with tempfile.TemporaryDirectory() as d, override_settings(DOCUMENTS_ROOT=d, DOCUMENTS_IN_DATABASE=False):
            folder = Path(d) / "2026" / "1"
            folder.mkdir(parents=True)
            (folder / "scan.pdf").write_bytes(b"%PDF other user")
            # The name looked free when checked, then another upload took it (the race).
            with mock.patch.object(Path, "exists", return_value=False):
                rel, _, _ = storage.save(SimpleUploadedFile("scan.pdf", b"%PDF mine"), "2026/1")
            self.assertEqual((folder / "scan.pdf").read_bytes(), b"%PDF other user")
            self.assertEqual((Path(d) / rel).read_bytes(), b"%PDF mine")

    def test_printed_boxes_never_cut_digits(self):
        from p1.templatetags.p1_print import boxes

        self.assertIn("<i aria-hidden=\"true\">3</i>", boxes("35,5", 3))

    def test_repeated_autumn_hour_is_accepted(self):
        from core.sheetforms import DT_INPUT_FORMATS, LocalDateTimeField

        f = LocalDateTimeField(input_formats=DT_INPUT_FORMATS)
        self.assertEqual(f.clean("25.10.2026 02:30").isoformat(), "2026-10-25T02:30:00+02:00")
        with self.assertRaises(Exception):
            f.clean("29.03.2026 02:30")  # does not exist: clocks jump from 02:00 to 03:00

    def test_reports_by_month_filter_by_the_fire_year(self):
        from django.db import connection

        from statistika.reports import BY_KEY

        for key in ("p1-godina-mesec", "p1-sredstva", "p2-godina-mesec"):
            sql, params = BY_KEY[key].query(2026)
            self.assertIn("EXTRACT(YEAR FROM p.", sql.split("WHERE", 1)[1], key)
            with connection.cursor() as cur:
                cur.execute(sql, params)  # valid SQL
        self.assertIn("p.godina = ", BY_KEY["p1-opstina"].query(2026)[0])

    def test_all_19_reports_run_without_access_tools(self):
        """tests/test_statistika.py needs mdbtools for the DEMO data; this runs every report's SQL everywhere."""
        from django.db import connection

        from statistika.reports import REPORTS

        with connection.cursor() as cur:
            for r in REPORTS:
                for year in (None, 2026):
                    cur.execute(*r.query(year))
                    self.assertEqual(len(cur.description), len(r.columns), r.key)
