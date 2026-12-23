"""Staff list import from Excel (smeni/staff_import.py). Fictional people only."""

import io
from datetime import date

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from openpyxl import Workbook

from accounts import roles
from smeni.models import Vraboten
from smeni.raspored import shift_on
from smeni.staff_import import StaffImportError, import_staff

from .helpers import login_fully, make_user

HEAD = ["Име", "Презиме", "Смена", "Работно место", "Националност", "вероисповед"]
D = date(2026, 12, 1)


def xlsx(*rows, head=HEAD):
    wb = Workbook()
    ws = wb.active
    ws.append(head)
    for r in rows:
        ws.append(list(r))
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


FILE = xlsx(
    ["Ана", "Прва", 1, "Пожарникар спасител", "Македонка", None],
    ["Борис", "Втор", 2.0, "Водач на група", "Албанец (православен)", None],
    ["Цане", "Трет", None, "Командант на бригада", "Албанец", None],
    ["Дафина", "Четврта", "IV", "Пожарникар спасител", "Словенка", None],
    ["Ема", "Петта", 3, "Пожарникар спасител", "Македонец - муслиман", None],
    [None, None, None, 208, None, None],  # total line
)


def person(ime):
    return Vraboten.objects.get(ime=ime)


class StaffImportTests(TestCase):
    def test_new_people_with_community_and_religion_rules(self):
        stats = import_staff(FILE, D)
        self.assertEqual(stats["нови"], 5)
        self.assertEqual({v.ime: (v.smena_id, v.nacionalnost, v.veroispoved, v.sluzben_broj) for v in Vraboten.objects.all()}, {
            "Ана": (1, "Македонец", "Православна", None),
            "Борис": (2, "Албанец", "Православна", None),
            "Цане": (None, "Албанец", "Исламска", None),
            "Дафина": (4, "Друга", "Друга", None),
            "Ема": (3, "Македонец", "Исламска", None),
        })

    def test_dry_run_saves_nothing(self):
        stats = import_staff(FILE, D, dry_run=True)
        self.assertEqual(stats["нови"], 5)
        self.assertFalse(Vraboten.objects.exists())

    def test_reimport_matches_by_name_and_keeps_past_shift(self):
        import_staff(FILE, D)
        moved = xlsx(["Ана", "Прва", 3, "Пожарникар спасител", "Македонка", None])
        stats = import_staff(moved, D)
        self.assertEqual((stats.get("нови", 0), stats["променета смена"]), (0, 1))
        a = person("Ана")
        self.assertEqual((a.smena_id, shift_on(a, date(2026, 11, 30)), shift_on(a, D)), (3, 1, 3))
        self.assertEqual(stats["активни во системот, ги нема во датотеката"], 4)

    def test_errors_save_nothing(self):
        bad = xlsx(["Ана", "Прва", 5, "", "", None], ["Борис", None, 1, "", "", None],
                   ["Цане", "Трет", 1, "", "", None], ["Цане", "Трет", 2, "", "", None])
        with self.assertRaises(StaffImportError) as ctx:
            import_staff(bad, D)
        self.assertIn("ред 2: непозната смена „5“", str(ctx.exception))
        self.assertIn("ред 3: недостига име или презиме", str(ctx.exception))
        self.assertIn("ред 5: ист човек", str(ctx.exception))
        self.assertFalse(Vraboten.objects.exists())
        with self.assertRaises(StaffImportError):
            import_staff(xlsx(["x"], head=["Нешто"]), D)

    def test_too_long_value_and_repeated_badge_are_row_errors(self):
        head = ["Службен број", "Име", "Презиме", "Смена", "Телефон"]
        for rows, text in (([["77", "Ана", "Прва", 1, "0" * 40]], "ред 2: телефон"),
                           ([["77", "Ана", "Прва", 1, ""], ["77", "Борис", "Втор", 1, ""]], "ред 3")):
            with self.assertRaisesMessage(StaffImportError, text):
                import_staff(xlsx(*rows, head=head), D)
            self.assertFalse(Vraboten.objects.exists())

    def test_badge_number_column_wins_over_name(self):
        Vraboten.objects.create(sluzben_broj="100", ime="Стар", prezime="Запис", smena_id=1)
        import_staff(xlsx(["100", "Ана", "Прва", 2], head=["Службен број", "Име", "Презиме", "Смена"]), D)
        v = Vraboten.objects.get(sluzben_broj="100")
        self.assertEqual((v.ime, v.smena_id, Vraboten.objects.count()), ("Ана", 2, 1))

    def test_command_and_pages_with_people_without_badge_or_shift(self):
        import tempfile, os

        with tempfile.NamedTemporaryFile(suffix=".xlsx", delete=False) as f:
            f.write(FILE)
        try:
            call_command("import_staff", f.name, stdout=io.StringIO())
        finally:
            os.unlink(f.name)
        self.assertEqual(Vraboten.objects.count(), 5)
        login_fully(self.client, make_user("k", roles=[roles.COMMANDER]))
        page = self.client.get(reverse("smeni:vraboteni"))
        self.assertContains(page, "Трет")  # no shift: shown to those who see all shifts
        self.assertNotContains(page, "None")
        for url in ("/smeni/casovi/?godina=2026&mesec=12&smena=1", "/smeni/den/?datum=2026-12-02", "/smeni/otsustva/"):
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, url)
            self.assertNotContains(r, "Трет", msg_prefix=url)
        leader = make_user("kom1", roles=[roles.SHIFT_LEADER], smena_id=1)
        login_fully(self.client, leader)
        self.assertNotContains(self.client.get(reverse("smeni:vraboteni")), "Трет")
        # The form saves a person without badge number and without shift.
        login_fully(self.client, make_user("k2", roles=[roles.COMMANDER]))
        c = person("Цане")
        r = self.client.post(reverse("smeni:vraboten_uredi", args=[c.pk]), {
            "sluzben_broj": "", "ime": "Цане", "prezime": "Трет", "smena": "", "veroispoved": "Исламска",
            "nacionalnost": "Албанец", "redosled": 1, "aktiven": "on"})
        self.assertEqual(r.status_code, 302)
        c.refresh_from_db()
        self.assertEqual((c.sluzben_broj, c.smena_id), (None, None))
