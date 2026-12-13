"""Days set by hand in the hours table, and the staff list's sensitive columns."""

from datetime import date

from django.test import TestCase
from django.urls import reverse

from accounts import roles
from smeni.days import set_day
from smeni.models import IzmenaDen, Otsustvo, Vraboten
from smeni.raspored import month_days, month_report, shift_on

from .helpers import login_fully, make_user


def row(v, y=2026, m=11):
    return next(r for r in month_report(y, m, smena=shift_on(v, month_days(y, m)[-1]))["rows"] if r.employee == v)


class SetDayTests(TestCase):
    """November 2026, shift 1: day shift on 02.11 and 10.11, off on 04.11 (cycle start 01.01.2027)."""

    @classmethod
    def setUpTestData(cls):
        cls.v = Vraboten.objects.create(sluzben_broj="T1", ime="Петар", prezime="Тестов", smena_id=1)

    def test_scheduled_day_changed_to_night_and_back(self):
        before = row(self.v)
        set_day(self.v, date(2026, 11, 2), "N")
        after = row(self.v)
        self.assertEqual(IzmenaDen.objects.get().vid, "N")
        self.assertEqual((after.worked, after.night - before.night), (before.worked, 8))
        self.assertIn("c-edit", after.cells[1][1])
        self.assertIn("по распоред: денска", after.cells[1][2])
        set_day(self.v, date(2026, 11, 2), "D")  # the same as the schedule: the change goes
        self.assertFalse(IzmenaDen.objects.exists())
        self.assertEqual(row(self.v).night, before.night)

    def test_extra_shift_on_a_free_day_and_day_off(self):
        before = row(self.v)
        set_day(self.v, date(2026, 11, 4), "D")
        self.assertEqual(row(self.v).worked, before.worked + 12)
        set_day(self.v, date(2026, 11, 10), "OFF")
        self.assertEqual(row(self.v).worked, before.worked)

    def test_leave_days_join_and_split(self):
        set_day(self.v, date(2026, 11, 9), "GO")
        set_day(self.v, date(2026, 11, 10), "GO")
        set_day(self.v, date(2026, 11, 11), "B")
        self.assertEqual(list(Otsustvo.objects.order_by("od").values_list("vid", "od", "do")), [
            ("GO", date(2026, 11, 9), date(2026, 11, 10)), ("B", date(2026, 11, 11), date(2026, 11, 11))])
        set_day(self.v, date(2026, 11, 8), "GO")  # joins at the start
        set_day(self.v, date(2026, 11, 9), "D")  # splits it
        self.assertEqual(list(Otsustvo.objects.filter(vid="GO").order_by("od").values_list("od", "do")),
                         [(date(2026, 11, 8), date(2026, 11, 8)), (date(2026, 11, 10), date(2026, 11, 10))])
        set_day(self.v, date(2026, 11, 9), "GO")  # fills the gap: one absence again
        self.assertEqual(list(Otsustvo.objects.filter(vid="GO").values_list("od", "do")),
                         [(date(2026, 11, 8), date(2026, 11, 10))])
        self.assertEqual(row(self.v).vacation, 16)  # 08.11 is a Sunday: Mon 9 and Tue 10 count

    def test_leave_replaces_a_change_and_a_split_keeps_the_note(self):
        set_day(self.v, date(2026, 11, 4), "D")
        Otsustvo.objects.create(vraboten=self.v, vid="GO", od=date(2026, 11, 16), do=date(2026, 11, 20), zabeleska="Решение 12")
        set_day(self.v, date(2026, 11, 4), "PO")
        self.assertFalse(IzmenaDen.objects.exists())
        set_day(self.v, date(2026, 11, 18), "N")
        self.assertEqual(list(Otsustvo.objects.filter(vid="GO").order_by("od").values_list("od", "do", "zabeleska")), [
            (date(2026, 11, 16), date(2026, 11, 17), "Решение 12"), (date(2026, 11, 19), date(2026, 11, 20), "Решение 12")])

    def test_unknown_value(self):
        with self.assertRaises(ValueError):
            set_day(self.v, date(2026, 11, 2), "X")


class DayViewTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.v = Vraboten.objects.create(sluzben_broj="T1", ime="Петар", prezime="Тестов", smena_id=1,
                                        nacionalnost="Албанец", veroispoved="Исламска")
        cls.commander = make_user("komandant", roles=[roles.COMMANDER])
        cls.leader = make_user("komandir", roles=[roles.SHIFT_LEADER], smena_id=1)

    def post(self, **kw):
        data = {"vraboten": self.v.pk, "datum": "2026-11-04", "vrednost": "D",
                "next": reverse("smeni:casovi") + "?godina=2026&mesec=11&smena=1"}
        data.update(kw)
        return self.client.post(reverse("smeni:casovi_den"), data)

    def test_commandant_changes_a_day(self):
        login_fully(self.client, self.commander)
        page = self.client.get(reverse("smeni:casovi"), {"godina": 2026, "mesec": 11, "smena": 1})
        self.assertContains(page, 'class="cell-btn"')
        self.assertContains(page, 'id="day-menu"')
        r = self.post()
        self.assertRedirects(r, reverse("smeni:casovi") + f"?godina=2026&mesec=11&smena=1#v{self.v.pk}",
                             fetch_redirect_response=False)
        self.assertEqual(IzmenaDen.objects.get().created_by, self.commander)

    def test_shift_commander_only_looks(self):
        login_fully(self.client, self.leader)
        page = self.client.get(reverse("smeni:casovi"), {"godina": 2026, "mesec": 11, "smena": 1})
        self.assertNotContains(page, 'class="cell-btn"')
        self.assertEqual(self.post().status_code, 403)
        self.assertFalse(IzmenaDen.objects.exists())

    def test_bad_input_changes_nothing(self):
        login_fully(self.client, self.commander)
        self.assertEqual(self.post(vraboten="x").status_code, 403)
        r = self.post(vrednost="X", next="https://example.com/")
        self.assertRedirects(r, reverse("smeni:casovi") + f"#v{self.v.pk}", fetch_redirect_response=False)  # no outside redirect
        self.post(datum="2026-13-01")
        self.assertFalse(IzmenaDen.objects.exists() or Otsustvo.objects.exists())

    def test_staff_list_shows_community_and_religion_only_to_commandant(self):
        login_fully(self.client, self.commander)
        r = self.client.get(reverse("smeni:vraboteni"))
        self.assertContains(r, "Вероисповед")
        self.assertContains(r, "Исламска")
        self.assertNotContains(r, "Станица")
        login_fully(self.client, self.leader)
        r = self.client.get(reverse("smeni:vraboteni"))
        self.assertNotContains(r, "Вероисповед")
        self.assertNotContains(r, "Исламска")


class DayViewEditTests(TestCase):
    """Clicking a date in the schedule opens the day view: the Commandant changes a person's day there too."""

    @classmethod
    def setUpTestData(cls):
        cls.v = Vraboten.objects.create(sluzben_broj="T1", ime="Петар", prezime="Тестов", smena_id=1)
        cls.commander = make_user("komandant", roles=[roles.COMMANDER])
        cls.leader = make_user("komandir", roles=[roles.SHIFT_LEADER], smena_id=1)

    def page(self, d="2026-11-04"):
        return self.client.get(reverse("smeni:den"), {"datum": d})

    def test_commandant_edits_from_the_day_view(self):
        login_fully(self.client, self.commander)
        page = self.page()
        self.assertContains(page, f'data-day-v="{self.v.pk}"')
        self.assertContains(page, 'id="day-menu"')
        back = reverse("smeni:den") + "?datum=2026-11-04"
        r = self.client.post(reverse("smeni:casovi_den"),
                             {"vraboten": self.v.pk, "datum": "2026-11-04", "vrednost": "GO", "next": back})
        self.assertRedirects(r, f"{back}#v{self.v.pk}", fetch_redirect_response=False)
        self.assertTrue(Otsustvo.objects.filter(vraboten=self.v, od=date(2026, 11, 4), vid="GO").exists())
        self.assertContains(self.page(), 'data-day-now="GO"')  # now listed as absent, with its value
        # back to the shift that day: the absence day is freed
        self.client.post(reverse("smeni:casovi_den"), {"vraboten": self.v.pk, "datum": "2026-11-04",
                                                       "vrednost": "OFF", "next": back})
        self.assertFalse(Otsustvo.objects.exists())
        self.assertContains(self.page(), 'data-day-now="OFF"')  # in the "free that day" list

    def test_other_next_goes_to_the_hours_table(self):
        login_fully(self.client, self.commander)
        r = self.client.post(reverse("smeni:casovi_den"), {"vraboten": self.v.pk, "datum": "2026-11-04",
                                                           "vrednost": "N", "next": "https://example.com/"})
        self.assertRedirects(r, reverse("smeni:casovi") + f"#v{self.v.pk}", fetch_redirect_response=False)

    def test_shift_commander_only_looks(self):
        login_fully(self.client, self.leader)
        page = self.page()
        self.assertContains(page, "Тестов Петар")
        self.assertNotContains(page, "data-day-v")
        self.assertNotContains(page, 'id="day-menu"')
