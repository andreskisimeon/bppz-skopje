"""
The shift module must give exactly the commander's demo results.

tests/fixtures/commander_demo_2026_11.json was produced by running the demo's own
code (extracted unchanged from reference/commander-demo/app-readable.js into
tests/fixtures/commander_demo_core.js) with tests/fixtures/commander_demo_oracle.js:
  TZ=Europe/Skopje node tests/fixtures/commander_demo_oracle.js tests/fixtures/commander_demo_2026_11.json
"""

from datetime import date, datetime

from django.db import IntegrityError, transaction
from django.test import TestCase

from smeni.demo import create_demo_employees, load_fixture
from smeni.models import Otsustvo, Postavki, Vraboten
from smeni.raspored import day_plan, month_report, now_on_duty, shift_stats, month_plan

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

    def test_shift_statistics(self):
        stats = shift_stats(month_plan(2026, 11, ANCHOR))
        for s, ref in self.ref["shiftStats"].items():
            mine = stats[int(s)]
            self.assertEqual(
                (mine["day"], mine["night"], mine["shifts"], mine["hours"], mine["night_hours"], mine["sunday"], mine["off"]),
                (ref["dayCount"], ref["nightCount"], ref["totalShifts"], ref["totalHours"], ref["statutoryNightHours"],
                 ref["weekendHours"], ref["offCount"]), s)

    def test_every_employee_every_cell_and_total(self):
        report = month_report(2026, 11)
        rows = {r.employee.sluzben_broj: r for r in report["rows"]}
        self.assertEqual(len(rows), 240)
        for ref in self.ref["employees"]:
            r = rows[ref["badge"]]
            self.assertEqual([c[0] for c in r.cells], ref["cells"], ref["badge"])
            self.assertEqual(
                (r.worked, r.night, r.sunday, r.holiday, r.vacation, r.sick, r.paid, r.total),
                (ref["worked"], ref["night"], ref["sunday"], ref["holiday"], ref["vacation"], ref["sick"], ref["paid"],
                 ref["total"]), ref["badge"])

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

    def test_now_on_duty(self):
        today = day_plan(date(2026, 11, 13), ANCHOR)
        self.assertEqual(now_on_duty(datetime(2026, 11, 13, 10, 0), ANCHOR)["shift"], today.day)
        self.assertEqual(now_on_duty(datetime(2026, 11, 13, 20, 0), ANCHOR)["shift"], today.night)
        yesterday = day_plan(date(2026, 11, 12), ANCHOR)
        self.assertEqual(now_on_duty(datetime(2026, 11, 13, 3, 0), ANCHOR)["shift"], yesterday.night)
