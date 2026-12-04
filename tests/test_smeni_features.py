"""Shift swaps, the employee card and the day view (features of the commander's app)."""

from datetime import date

from django.test import TestCase
from django.urls import reverse

from accounts import roles
from smeni import days
from smeni.models import IzmenaDen, Otsustvo, Vraboten, Zamena
from smeni.raspored import month_report

from .helpers import login_fully, make_user
from .test_smeni_days import row

# November 2026 with the cycle start 01.01.2027: on 02.11 shift 1 works the day, shift 2 the night;
# on 04.11 shifts 1 and 2 are off.
D_02 = date(2026, 11, 2)


class SwapTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = Vraboten.objects.create(sluzben_broj="A1", ime="Ана", prezime="Прва", smena_id=1)
        cls.b = Vraboten.objects.create(sluzben_broj="B2", ime="Борис", prezime="Втор", smena_id=2)
        cls.c = Vraboten.objects.create(sluzben_broj="C1", ime="Цане", prezime="Трет", smena_id=1)

    def test_one_day_swap_exchanges_the_shifts_that_day(self):
        a_before, b_before = row(self.a), row(self.b)
        days.swap(self.a, self.b, "den", D_02, "договор")
        self.assertEqual((days.value_on(self.a, D_02), days.value_on(self.b, D_02)), ("N", "D"))
        self.assertEqual(IzmenaDen.objects.count(), 2)
        a_after, b_after = row(self.a), row(self.b)
        self.assertEqual((a_after.worked, a_after.night), (a_before.worked, a_before.night + 8))
        self.assertEqual((b_after.worked, b_after.night), (b_before.worked, b_before.night - 8))
        z = Zamena.objects.get()
        self.assertEqual((z.smena_prv, z.smena_vtor, z.pricina), (1, 2, "договор"))

    def test_nothing_to_swap_or_someone_on_leave(self):
        with self.assertRaises(days.SwapError):
            days.swap(self.a, self.c, "den", D_02, "")  # both on the day shift
        with self.assertRaises(days.SwapError):
            days.swap(self.a, self.b, "den", date(2026, 11, 4), "")  # both off
        Otsustvo.objects.create(vraboten=self.b, vid="GO", od=D_02, do=D_02)
        with self.assertRaises(days.SwapError):
            days.swap(self.a, self.b, "den", D_02, "")
        with self.assertRaises(days.SwapError):
            days.swap(self.a, self.a, "den", D_02, "")
        self.assertFalse(Zamena.objects.exists() or IzmenaDen.objects.exists())

    def test_permanent_swap_exchanges_the_shifts(self):
        days.swap(self.a, self.b, "trajna", D_02, "премин")
        self.a.refresh_from_db(); self.b.refresh_from_db()
        self.assertEqual((self.a.smena_id, self.b.smena_id), (2, 1))
        with self.assertRaises(days.SwapError):
            days.swap(self.a, Vraboten.objects.create(sluzben_broj="D2", ime="Д", prezime="Д", smena_id=2), "trajna", D_02, "")

    def test_permanent_swap_keeps_past_months(self):
        nov_a, nov_b = row(self.a), row(self.b)
        dec_c = row(self.c, 2026, 12)  # shift 1 in December
        days.swap(self.a, self.b, "trajna", date(2026, 12, 1), "премин")
        self.a.refresh_from_db(); self.b.refresh_from_db()
        # November: same shift tables and the same hours as before the swap.
        self.assertEqual(row(self.a).cells, nov_a.cells)
        self.assertEqual(row(self.b).cells, nov_b.cells)
        self.assertNotIn(self.a, [r.employee for r in month_report(2026, 11, smena=2)["rows"]])
        # December: B works shift 1's days, A no longer does.
        self.assertEqual(row(self.b, 2026, 12).cells, dec_c.cells)
        self.assertNotEqual(row(self.a, 2026, 12).cells, dec_c.cells)
        self.assertEqual(days.value_on(self.a, date(2026, 11, 2)), "D")  # still shift 1 on 02.11

    def test_shift_change_in_the_staff_form_keeps_past_months(self):
        nov = row(self.a)
        login_fully(self.client, make_user("k", roles=[roles.COMMANDER]))
        r = self.client.post(reverse("smeni:vraboten_uredi", args=[self.a.pk]), {
            "sluzben_broj": "A1", "ime": "Ана", "prezime": "Прва", "smena": 3, "smena_od": "01.12.2026",
            "veroispoved": "Православна", "nacionalnost": "Македонец", "redosled": 0, "aktiven": "on"})
        self.assertEqual(r.status_code, 302)
        self.a.refresh_from_db()
        self.assertEqual(self.a.smena_id, 3)
        self.assertEqual(row(self.a).cells, nov.cells)
        self.assertEqual(row(self.a, 2026, 12).employee, self.a)  # listed under shift 3 in December


class FeaturePageTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.a = Vraboten.objects.create(sluzben_broj="A1", ime="Ана", prezime="Прва", smena_id=1, telefon="070 111 222")
        cls.b = Vraboten.objects.create(sluzben_broj="B2", ime="Борис", prezime="Втор", smena_id=2)
        cls.commander = make_user("komandant", roles=[roles.COMMANDER])
        cls.leader = make_user("komandir", roles=[roles.SHIFT_LEADER], smena_id=1)
        cls.reader = make_user("citac", roles=[roles.READ_ONLY])

    def test_commandant_swaps_from_the_page(self):
        login_fully(self.client, self.commander)
        r = self.client.post(reverse("smeni:zameni"), {"prv": self.a.pk, "vtor": self.b.pk, "vid": "den",
                                                       "datum": "02.11.2026", "pricina": "договор"})
        self.assertRedirects(r, reverse("smeni:zameni"))
        self.assertContains(self.client.get(reverse("smeni:zameni")), "За еден ден")
        r = self.client.post(reverse("smeni:zameni"), {"prv": self.a.pk, "vtor": self.a.pk, "vid": "den",
                                                       "datum": "02.11.2026", "pricina": "x"})
        self.assertContains(r, "двајца различни")

    def test_shift_commander_sees_swaps_but_cannot_make_them(self):
        login_fully(self.client, self.leader)
        page = self.client.get(reverse("smeni:zameni"))
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, "Потврди замена")
        r = self.client.post(reverse("smeni:zameni"), {"prv": self.a.pk, "vtor": self.b.pk, "vid": "den",
                                                       "datum": "02.11.2026", "pricina": "x"})
        self.assertEqual(r.status_code, 403)

    def test_employee_card(self):
        Otsustvo.objects.create(vraboten=self.a, vid="B", od=date(2026, 11, 9), do=date(2026, 11, 10))
        login_fully(self.client, self.commander)
        r = self.client.get(reverse("smeni:karton", args=[self.a.pk]), {"godina": 2026, "mesec": 11})
        self.assertContains(r, "Работнички картон: Прва Ана")
        self.assertEqual(len(r.context["lines"]), 30)
        self.assertEqual(r.context["row"].sick, 16)
        self.assertEqual(sum(l["hours"] for l in r.context["lines"]), r.context["row"].total)
        login_fully(self.client, self.leader)  # shift 1 commander: own shift only
        self.assertEqual(self.client.get(reverse("smeni:karton", args=[self.b.pk])).status_code, 404)

    def test_day_view(self):
        Otsustvo.objects.create(vraboten=self.b, vid="GO", od=D_02, do=D_02)
        login_fully(self.client, self.commander)
        r = self.client.get(reverse("smeni:den"), {"datum": "2026-11-02"})
        self.assertEqual(([e for e, _ in r.context["roster"]["day"]], [e for e, _ in r.context["roster"]["away"]]),
                         ([self.a], [self.b]))
        self.assertContains(r, "Отсутни: 1")
        login_fully(self.client, self.reader)  # sees the shifts on duty, not the names
        r = self.client.get(reverse("smeni:den"), {"datum": "2026-11-02"})
        self.assertNotContains(r, "Прва")
        self.assertContains(r, "Смена 1")
        self.assertEqual(self.client.get(reverse("smeni:den"), {"datum": "bad"}).status_code, 200)  # falls back to today
