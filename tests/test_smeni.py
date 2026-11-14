"""
The shift module must give exactly the commander's demo results.

tests/fixtures/commander_demo_2026_11.json was produced by running the demo's own
code (extracted unchanged from reference/commander-demo/app-readable.js into
tests/fixtures/commander_demo_core.js) with tests/fixtures/commander_demo_oracle.js:
  TZ=Europe/Skopje node tests/fixtures/commander_demo_oracle.js tests/fixtures/commander_demo_2026_11.json
"""

import json
from datetime import date, datetime, timedelta
from pathlib import Path

from django.db import IntegrityError, transaction
from django.test import TestCase

from smeni.demo import create_demo_employees, load_fixture
from smeni.models import Otsustvo, Postavki, Vraboten
from smeni.raspored import (day_plan, holiday_for, holidays_in, leave_days, month_days, month_plan, month_report,
                            now_on_duty, shift_stats)

ANCHOR = date(2027, 1, 1)


def hour_by_hour(employee, year, month, absent_days=()):
    """Independent check of the calendar-day rule: walk every hour of the month and ask who is on duty."""
    out = {"worked": 0, "night": 0, "sunday": 0, "holiday": 0}
    days = month_days(year, month)
    holidays = holidays_in(days[0] - timedelta(days=1), days[-1] + timedelta(days=1))
    for d in days:
        for h in range(24):
            if 7 <= h < 19:
                start, phase = d, "DAY"
            elif h >= 19:
                start, phase = d, "NIGHT"
            else:
                start, phase = d - timedelta(days=1), "NIGHT"
            p = day_plan(start, ANCHOR)
            if (p.day if phase == "DAY" else p.night) != employee.smena_id or start in absent_days:
                continue
            out["worked"] += 1
            out["night"] += h >= 22 or h < 6
            out["sunday"] += d.weekday() == 6
            out["holiday"] += holiday_for(employee, holidays.get(d, [])) is not None
    return out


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

    def test_shift_hours_by_calendar_day(self):
        stats = shift_stats(month_plan(2026, 11, ANCHOR), ANCHOR)
        for smena in (1, 2, 3, 4):
            emp = Vraboten(smena_id=smena, veroispoved="Друга", nacionalnost="Друга")
            check = hour_by_hour(emp, 2026, 11)
            mine = stats[smena]
            self.assertEqual((mine["hours"], mine["night_hours"], mine["sunday"]),
                             (check["worked"], check["night"], check["sunday"]), smena)
        # Every hour of November is covered by exactly one shift.
        self.assertEqual(sum(stats[s]["hours"] for s in stats), 30 * 24)
        self.assertEqual(sum(stats[s]["night_hours"] for s in stats), 30 * 8)

    def test_every_employee_cells_as_demo_and_hours_by_calendar_day(self):
        report = month_report(2026, 11)
        rows = {r.employee.sluzben_broj: r for r in report["rows"]}
        self.assertEqual(len(rows), 240)
        absent = {}
        for leave in self.ref["leaves"]:
            d0, d1 = date.fromisoformat(leave["startDate"]), date.fromisoformat(leave["endDate"])
            absent[leave["employeeId"]] = {d0 + timedelta(days=i) for i in range((d1 - d0).days + 1)}
        for ref in self.ref["employees"]:
            r = rows[ref["badge"]]
            self.assertEqual([c[0] for c in r.cells], ref["cells"], ref["badge"])
            # No leave in this data falls on a holiday, so leave hours are the demo's.
            self.assertEqual((r.vacation, r.sick, r.paid), (ref["vacation"], ref["sick"], ref["paid"]), ref["badge"])
            check = hour_by_hour(r.employee, 2026, 11, absent.get(ref["id"], set()))
            self.assertEqual((r.worked, r.night, r.sunday, r.holiday),
                             (check["worked"], check["night"], check["sunday"], check["holiday"]), ref["badge"])
            self.assertEqual(r.total, r.worked + r.vacation + r.sick + r.paid)

    def test_night_shift_split_examples(self):
        # Shift on night duty on Saturday 28.11.2026: 5 h on Saturday, 7 h on Sunday 29.11.
        p = day_plan(date(2026, 11, 28), ANCHOR)
        emp = Vraboten.objects.filter(smena_id=p.night).first()
        rows = {r.employee.pk: r for r in month_report(2026, 11, smena=p.night)["rows"]}
        sunday_nights = [d for d in month_days(2026, 11) if d.weekday() == 5 and day_plan(d, ANCHOR).night == p.night]
        self.assertIn(date(2026, 11, 28), sunday_nights)
        self.assertGreaterEqual(rows[emp.pk].sunday, 7)
        # Night shift starting 30.11 gives 5 h to November; the 7 h after midnight belong to December.
        last = day_plan(date(2026, 11, 30), ANCHOR).night
        dec = {r.employee.pk: r for r in month_report(2026, 12, smena=last)["rows"]}
        e = Vraboten.objects.filter(smena_id=last, aktiven=True).exclude(otsustva__od__lte=date(2026, 12, 1),
                                                                         otsustva__do__gte=date(2026, 11, 30)).first()
        self.assertEqual(dec[e.pk].worked, hour_by_hour(e, 2026, 12)["worked"])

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

    def test_annual_leave_not_counted_on_holiday(self):
        # 08.12.2026 (Tuesday) Св. Климент Охридски, state holiday.
        v = Vraboten.objects.filter(smena_id=1).first()
        Otsustvo.objects.create(vraboten=v, vid="GO", od=date(2026, 12, 7), do=date(2026, 12, 11))
        self.assertEqual(leave_days(v, "GO", date(2026, 12, 7), date(2026, 12, 11)), 4)
        row = next(r for r in month_report(2026, 12, smena=1)["rows"] if r.employee == v)
        self.assertEqual(row.vacation, 32)
        self.assertIn("c-free", row.cells[7][1])

    def test_sick_leave_still_counts_on_holiday(self):
        v = Vraboten.objects.filter(smena_id=2).first()
        Otsustvo.objects.create(vraboten=v, vid="B", od=date(2026, 12, 7), do=date(2026, 12, 11))
        row = next(r for r in month_report(2026, 12, smena=2)["rows"] if r.employee == v)
        self.assertEqual(row.sick, 40)

    def test_religious_holiday_only_for_that_religion(self):
        # 25.12.2026 (Friday) Catholic Christmas: a leave day for others, not for Catholic employees.
        cat = Vraboten.objects.filter(veroispoved="Католичка").first()
        orth = Vraboten.objects.filter(veroispoved="Православна").first()
        self.assertEqual(leave_days(cat, "GO", date(2026, 12, 21), date(2026, 12, 25)), 4)
        self.assertEqual(leave_days(orth, "GO", date(2026, 12, 21), date(2026, 12, 25)), 5)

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
