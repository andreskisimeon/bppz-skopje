"""
The shift module must give exactly the commander's demo results.

tests/fixtures/commander_demo_2026_11.json was produced by running the demo's own
code (extracted unchanged from reference/commander-demo/app-readable.js into
tests/fixtures/commander_demo_core.js) with tests/fixtures/commander_demo_oracle.js:
  TZ=Europe/Skopje node tests/fixtures/commander_demo_oracle.js tests/fixtures/commander_demo_2026_11.json
AppParityTests runs the current app's code (tests/fixtures/app_hours.js) and compares every number.
"""

import json
import os
import shutil
import subprocess
import tempfile
from datetime import date, datetime
from pathlib import Path

from django.db import IntegrityError, transaction
from django.test import TestCase

from smeni.demo import create_demo_employees, load_fixture
from smeni.models import Otsustvo, Postavki, Vraboten
from smeni.raspored import day_plan, leave_days, month_plan, month_report, now_on_duty, shift_stats

ANCHOR = date(2027, 1, 1)


class CommanderDemoParityTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.ref = load_fixture()
        cls.by_id = create_demo_employees()

    def test_anchor_is_demo_default(self):
        self.assertEqual(Postavki.current().anchor, ANCHOR)

    def test_rotation_every_day_of_november(self):
        for d in self.ref["days"]:
            p = day_plan(date.fromisoformat(d["date"]), ANCHOR)
            self.assertEqual((p.day, p.night, p.off), (d["day"], d["night"], (d["off1"], d["off2"])), d["date"])

    def test_shift_counts_as_demo(self):
        stats = shift_stats(month_plan(2026, 11, ANCHOR), ANCHOR)
        for s, ref in self.ref["shiftStats"].items():
            mine = stats[int(s)]
            self.assertEqual((mine["day"], mine["night"], mine["shifts"], mine["off"]),
                             (ref["dayCount"], ref["nightCount"], ref["totalShifts"], ref["offCount"]), s)

    def test_every_employee_cells_and_hours_as_demo(self):
        """The demo's own numbers (tests/fixtures/commander_demo_2026_11.json) for all 240 people."""
        rows = {r.employee.sluzben_broj: r for r in month_report(2026, 11)["rows"]}
        self.assertEqual(len(rows), 240)
        for ref in self.ref["employees"]:
            r = rows[ref["badge"]]
            self.assertEqual([c[0] for c in r.cells], ref["cells"], ref["badge"])
            self.assertEqual((r.worked, r.night, r.sunday, r.holiday, r.vacation, r.sick, r.paid, r.total),
                             tuple(ref[k] for k in ("worked", "night", "sunday", "holiday", "vacation", "sick",
                                                    "paid", "total")), ref["badge"])

    def test_shift_hours_as_demo(self):
        stats = shift_stats(month_plan(2026, 11, ANCHOR), ANCHOR)
        for s, ref in self.ref["shiftStats"].items():
            mine = stats[int(s)]
            self.assertEqual((mine["hours"], mine["night_hours"], mine["sunday"]),
                             (ref["totalHours"], ref["statutoryNightHours"], ref["weekendHours"]), s)
    def test_holidays_follow_religion_and_community(self):
        rows = {r.employee.sluzben_broj: r for r in month_report(2026, 11)["rows"]}
        with_holiday = {(r.employee.nacionalnost, r.employee.veroispoved) for r in rows.values() if r.holiday}
        # November 2026: 1.11 All Saints (Catholic), 22.11 Albanian alphabet day.
        self.assertTrue(all(n == "Албанец" or v == "Католичка" for n, v in with_holiday))

    def test_one_shift_only(self):
        report = month_report(2026, 11, smena=2)
        self.assertEqual({r.employee.smena_id for r in report["rows"]}, {2})
        self.assertEqual(len(report["rows"]), 60)


class AbsenceRuleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        create_demo_employees(with_absences=False)

    def test_overlapping_absence_refused(self):
        v = Vraboten.objects.first()
        Otsustvo.objects.create(vraboten=v, vid="GO", od=date(2026, 11, 2), do=date(2026, 11, 6))
        with self.assertRaises(IntegrityError), transaction.atomic():
            Otsustvo.objects.create(vraboten=v, vid="B", od=date(2026, 11, 6), do=date(2026, 11, 9))
        Otsustvo.objects.create(vraboten=v, vid="B", od=date(2026, 11, 7), do=date(2026, 11, 9))

    def test_end_before_start_refused(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Otsustvo.objects.create(vraboten=Vraboten.objects.first(), vid="GO", od=date(2026, 11, 6), do=date(2026, 11, 2))

    def test_annual_leave_counts_on_holiday_as_in_the_app(self):
        # 08.12.2026 (Tuesday) Св. Климент Охридски, state holiday: the app still credits 8 h (weekday).
        v = Vraboten.objects.filter(smena_id=1).first()
        Otsustvo.objects.create(vraboten=v, vid="GO", od=date(2026, 12, 7), do=date(2026, 12, 13))
        self.assertEqual(leave_days(v, "GO", date(2026, 12, 7), date(2026, 12, 13)), 5)
        row = next(r for r in month_report(2026, 12, smena=1)["rows"] if r.employee == v)
        self.assertEqual(row.vacation, 40)
        self.assertIn("c-free", row.cells[11][1])  # Saturday 12.12: not counted

    def test_sick_leave_still_counts_on_holiday(self):
        v = Vraboten.objects.filter(smena_id=2).first()
        Otsustvo.objects.create(vraboten=v, vid="B", od=date(2026, 12, 7), do=date(2026, 12, 11))
        row = next(r for r in month_report(2026, 12, smena=2)["rows"] if r.employee == v)
        self.assertEqual(row.sick, 40)

    def test_now_on_duty(self):
        today = day_plan(date(2026, 11, 13), ANCHOR)
        self.assertEqual(now_on_duty(datetime(2026, 11, 13, 10, 0), ANCHOR)["shift"], today.day)
        self.assertEqual(now_on_duty(datetime(2026, 11, 13, 20, 0), ANCHOR)["shift"], today.night)
        yesterday = day_plan(date(2026, 11, 12), ANCHOR)
        self.assertEqual(now_on_duty(datetime(2026, 11, 13, 3, 0), ANCHOR)["shift"], yesterday.night)


class ShiftScopeTests(TestCase):
    """Commandant sees every shift and manages absences; a shift commander only their own shift."""

    @classmethod
    def setUpTestData(cls):
        from accounts import roles
        from tests.helpers import make_user

        create_demo_employees()
        cls.komandant = make_user("komandant", roles=[roles.COMMANDER])
        cls.sm1 = make_user("sm1", roles=[roles.SHIFT_LEADER])
        cls.sm1.smena_id = 1
        cls.sm1.save()
        cls.no_shift = make_user("sm0", roles=[roles.SHIFT_LEADER])
        v2 = Vraboten.objects.filter(smena_id=2).first()
        v1 = Vraboten.objects.filter(smena_id=1).first()
        cls.sick2 = Otsustvo.objects.create(vraboten=v2, vid="B", od=date(2026, 12, 1), do=date(2026, 12, 2), zabeleska="Дознака 2")
        cls.sick1 = Otsustvo.objects.create(vraboten=v1, vid="B", od=date(2026, 12, 1), do=date(2026, 12, 2), zabeleska="Дознака 1")

    def login(self, user):
        from tests.helpers import login_fully

        login_fully(self.client, user)

    def test_shift_commander_sees_only_own_shift(self):
        self.login(self.sm1)
        page = self.client.get("/smeni/casovi/?godina=2026&mesec=11&smena=2")
        self.assertEqual(page.context["smena"].broj, 1)
        self.assertEqual([s.broj for s in page.context["smeni"]], [1])
        excel = self.client.get("/smeni/casovi/excel/?godina=2026&mesec=11&smena=3")
        self.assertIn("smena1", excel["Content-Disposition"])
        staff = self.client.get("/smeni/vraboteni/?smena=2")
        self.assertEqual({v.smena_id for v in staff.context["page"]}, set())
        absences = self.client.get("/smeni/otsustva/?godina=2026&mesec=12")
        self.assertContains(absences, "Дознака 1")
        self.assertNotContains(absences, "Дознака 2")

    def test_shift_commander_cannot_enter_absences(self):
        self.login(self.sm1)
        self.assertEqual(self.client.get("/smeni/otsustva/novo/").status_code, 403)
        self.assertEqual(self.client.post(f"/smeni/otsustva/{self.sick1.pk}/izbrisi/").status_code, 403)

    def test_shift_commander_without_shift_is_refused(self):
        self.login(self.no_shift)
        self.assertEqual(self.client.get("/smeni/casovi/").status_code, 403)

    def test_commandant_sees_all_and_manages_absences(self):
        self.login(self.komandant)
        page = self.client.get("/smeni/casovi/?godina=2026&mesec=11&smena=3")
        self.assertEqual(page.context["smena"].broj, 3)
        absences = self.client.get("/smeni/otsustva/?godina=2026&mesec=12")
        self.assertContains(absences, "Дознака 1")
        self.assertContains(absences, "Дознака 2")
        self.assertEqual(self.client.get("/smeni/otsustva/novo/").status_code, 200)


class CommanderLeavesTests(TestCase):
    """tests/fixtures/commander_leaves_2026_11.json: absences exported from the commander's app (14.11.2026),
    with the hours the app credited. The same rules here must give the same hours."""

    @classmethod
    def setUpTestData(cls):
        create_demo_employees(with_absences=False)
        cls.leaves = json.loads((Path(__file__).parent / "fixtures" / "commander_leaves_2026_11.json").read_text("utf-8"))
        staff = {v.sluzben_broj: v for v in Vraboten.objects.all()}
        cls.by_id = {e["id"]: staff[e["badge"]] for e in load_fixture()["employees"]}

    def test_credited_hours_match_the_app(self):
        types = {"vacation": "GO", "sick": "B", "paid_leave": "PO"}
        checked = 0
        for leave in self.leaves:
            v = self.by_id.get(leave["employeeId"])
            if v is None:
                continue
            od, do = date.fromisoformat(leave["startDate"]), date.fromisoformat(leave["endDate"])
            days = leave_days(v, types[leave["type"]], od, do)
            self.assertEqual((days, days * 8), (leave["workingDaysCount"], leave["creditedHours"]), leave["id"])
            checked += 1
        self.assertEqual(checked, 40)

    def test_import_skips_unknown_people_and_overlaps(self):
        from smeni.demo import create_commander_leaves

        created, skipped = create_commander_leaves()
        self.assertEqual(created, 39)
        self.assertEqual(sorted(s[0] for s in skipped),
                         ["Александар Ристевски", "Беким Исмаили", "Горан Трајковски", "Зоран Стојановски"])
        goran = Otsustvo.objects.get(vraboten__sluzben_broj="БППЗ-1003", od=date(2026, 11, 11))
        self.assertEqual((goran.vid, goran.do), ("PO", date(2026, 11, 15)))  # the longer of the two is kept
        self.assertEqual(create_commander_leaves(), (0, skipped))  # running it again changes nothing



class PreciseHoursTests(TestCase):
    """Real hours across clock changes, the monthly norm and the difference (brigade request, 14.11.2026)."""

    @classmethod
    def setUpTestData(cls):
        create_demo_employees(with_absences=False)

    def test_norm_and_difference(self):
        # November 2026: 21 weekdays. Macedonians (Orthodox) have no weekday holiday -> 168 h.
        # 22.11.2026 (Albanian community day) is a Sunday, so it does not lower the norm.
        rows = month_report(2026, 11)["rows"]
        mk = next(r for r in rows if r.employee.nacionalnost == "Македонец" and r.employee.veroispoved == "Православна")
        self.assertEqual(mk.norm, 21 * 8)
        self.assertEqual(mk.difference, mk.total - 168)
        # January 2027: 21 weekdays; 1.1 (Fri) and 7.1 (Thu) are state holidays -> 19 days for everyone.
        # 6.1 and 19.1 (Orthodox only) do not lower the norm: the app counts state holidays only (`ne`).
        jan = month_report(2027, 1)["rows"]
        self.assertEqual({r.norm for r in jan}, {19 * 8})

    def test_hours_page_and_excel_show_the_new_columns(self):
        from tests.helpers import login_fully, make_user
        from accounts import roles

        user = make_user("komandant", roles=[roles.COMMANDER])
        login_fully(self.client, user)
        page = self.client.get("/smeni/casovi/?godina=2026&mesec=10&smena=1")
        for text in ("Норма", "Дн.", "Одработени часови", "иста како во апликацијата"):
            self.assertContains(page, text)
        xlsx = self.client.get("/smeni/casovi/excel/?godina=2026&mesec=10&smena=1")
        from io import BytesIO
        from openpyxl import load_workbook

        ws = load_workbook(BytesIO(xlsx.content)).active
        head = [c.value for c in ws[4]]
        self.assertEqual(head[-11:], ["Одработени", "Дневни (06–22)", "Ноќни (22–06)", "Недела", "Празник", "ГО", "Б", "ПО",
                                      "Вкупно", "Норма", "Разлика"])

    def test_bad_year_in_the_address_does_not_crash(self):
        from accounts import roles
        from tests.helpers import login_fully, make_user

        login_fully(self.client, make_user("k2", roles=[roles.COMMANDER]))
        for url in ("/smeni/praznici/?godina=0", "/smeni/praznici/?godina=99999", "/smeni/otsustva/?godina=0&mesec=1"):
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_absence_of_inactive_employee_can_still_be_edited(self):
        from accounts import roles
        from tests.helpers import login_fully, make_user

        v = Vraboten.objects.filter(smena_id=1).first()
        a = Otsustvo.objects.create(vraboten=v, vid="B", od=date(2026, 11, 2), do=date(2026, 11, 3))
        v.aktiven = False
        v.save()
        login_fully(self.client, make_user("k3", roles=[roles.COMMANDER]))
        response = self.client.post(f"/smeni/otsustva/{a.pk}/", {"vraboten": v.pk, "vid": "B", "od": "2026-11-02",
                                                                "do": "2026-11-04", "zabeleska": ""})
        self.assertEqual(response.status_code, 302)
        a.refresh_from_db()
        self.assertEqual(a.do, date(2026, 11, 4))



NODE = shutil.which("node")


class AppParityTests(TestCase):
    """Runs the commander's app's own hours code (tests/fixtures/app_hours.js, cut unchanged from its bundle by
    tests/fixtures/extract_app_hours.py) on the same people and absences, and compares every number of every
    person for six months that include both clock changes, state, religious and community holidays."""

    MONTHS = [(2026, 10), (2026, 11), (2026, 12), (2027, 1), (2027, 2), (2027, 3)]
    LEAVE = {"GO": "vacation", "B": "sick", "PO": "paid_leave"}

    @classmethod
    def setUpTestData(cls):
        from smeni.demo import create_commander_leaves

        create_demo_employees(with_absences=False)
        create_commander_leaves()
        # Extra cases: leave over a state holiday, over a weekend, and a Catholic on Catholic Christmas.
        v = Vraboten.objects.filter(smena_id=1).first()
        Otsustvo.objects.create(vraboten=v, vid="GO", od=date(2026, 12, 7), do=date(2026, 12, 13))
        cat = Vraboten.objects.filter(veroispoved="Католичка").first()
        Otsustvo.objects.create(vraboten=cat, vid="PO", od=date(2026, 12, 24), do=date(2026, 12, 25))

    def app_numbers(self):
        employees = [{"id": str(v.pk), "shift": v.smena_id, "religion": v.veroispoved, "nationality": v.nacionalnost}
                     for v in Vraboten.objects.filter(aktiven=True)]
        leaves = [{"employeeId": str(o.vraboten_id), "type": self.LEAVE[o.vid], "startDate": o.od.isoformat(),
                   "endDate": o.do.isoformat()} for o in Otsustvo.objects.all()]
        fixtures = Path(__file__).parent / "fixtures"
        with tempfile.TemporaryDirectory() as tmp:
            inp, out = Path(tmp) / "in.json", Path(tmp) / "out.json"
            inp.write_text(json.dumps({"employees": employees, "leaves": leaves,
                                       "months": [[y, m - 1] for y, m in self.MONTHS]}), "utf-8")
            subprocess.run([NODE, str(fixtures / "run_app_hours.js"), str(fixtures / "app_hours.js"), str(inp), str(out)],
                           check=True, env={**os.environ, "TZ": "Europe/Skopje"}, timeout=60)
            return json.loads(out.read_text("utf-8"))

    def test_every_number_equals_the_app(self):
        if NODE is None:
            self.skipTest("node not installed")
        app = self.app_numbers()
        compared = 0
        for (y, m), data in zip(self.MONTHS, app):
            mine = {str(r.employee.pk): r for r in month_report(y, m)["rows"]}
            for a in data["rows"]:
                r = mine[a["id"]]
                ours = (r.worked, r.day, r.night, r.sunday, r.holiday, r.vacation, r.sick, r.paid, r.total, r.norm,
                        r.difference)
                theirs = (a["worked"], a["day"], a["night"], a["sunday"], a["holiday"], a["vacation"], a["sick"],
                          a["paid"], a["total"], data["norm"], a["balance"])
                self.assertEqual(ours, theirs, f"{y}-{m:02d} {r.employee}")
                compared += 1
        self.assertEqual(compared, 6 * 240)
