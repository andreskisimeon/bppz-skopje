"""Wrong input in the shifts module (found in the check of 23.12.2026): a message or today's page, never an error."""

from datetime import date

from django.core.exceptions import ValidationError
from django.test import TestCase
from django.urls import reverse

from accounts.roles import ADMINISTRATOR
from smeni import days
from smeni.forms import VrabotenForm
from smeni.models import IzmenaDen, Otsustvo, Praznik, Vraboten, Zamena

from .helpers import login_fully, make_user


class WrongInputTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.admin = make_user("admin1", roles=[ADMINISTRATOR])
        cls.a = Vraboten.objects.create(ime="Ана", prezime="Анова", smena_id=1)
        cls.b = Vraboten.objects.create(ime="Бојан", prezime="Бојанов", smena_id=2)

    def setUp(self):
        login_fully(self.client, self.admin)

    def test_impossible_dates_show_today(self):
        for value in ("0001-01-01", "9999-12-31", "1989-12-31", "x"):
            r = self.client.get(reverse("smeni:den"), {"datum": value})
            self.assertEqual(r.status_code, 200, value)
            self.assertEqual(r.context["d"], r.context["today"], value)

    def test_wrong_month_in_absences(self):
        for params in ({"godina": "²", "mesec": "1"}, {"godina": "2026", "mesec": "²"}, {"godina": "9" * 5000, "mesec": "1"}):
            self.assertEqual(self.client.get(reverse("smeni:otsustva"), params).status_code, 200)

    def test_absence_with_a_wrong_year_is_refused(self):
        for d in ("31.12.9999", "01.01.0226"):
            r = self.client.post(reverse("smeni:otsustvo_novo"), {"vraboten": self.a.pk, "vid": "GO", "od": d, "do": d})
            self.assertContains(r, "Проверете ја годината")
        self.assertFalse(Otsustvo.objects.exists())

    def test_day_change_and_swap_with_a_wrong_year_are_refused(self):
        for value in ("GO", "D"):
            self.client.post(reverse("smeni:casovi_den"), {"vraboten": self.a.pk, "datum": "9999-12-31", "vrednost": value})
        r = self.client.post(reverse("smeni:zameni"), {"prv": self.a.pk, "vtor": self.b.pk, "vid": "den",
                                                       "datum": "31.12.9999", "pricina": "x"})
        self.assertContains(r, "Проверете ја годината")
        self.assertFalse(Otsustvo.objects.exists() or IzmenaDen.objects.exists() or Zamena.objects.exists())

    def test_holiday_on_a_day_that_does_not_exist(self):
        for den, mesec, godina in ((31, 4, None), (30, 2, None), (29, 2, 2027)):
            with self.assertRaises(ValidationError):
                Praznik(naziv="х", den=den, mesec=mesec, godina=godina).full_clean()
        Praznik(naziv="х", den=29, mesec=2).full_clean()


class SmallFixesTests(TestCase):
    def test_employee_form_is_styled(self):
        for employee in (Vraboten(), Vraboten.objects.create(ime="А", prezime="Б", smena_id=1)):
            form = VrabotenForm(instance=employee)
            self.assertEqual(form.fields["ime"].widget.attrs["class"], "input")
            self.assertEqual(form.fields["ime"].label, "Име")
            self.assertNotIn("class", form.fields["aktiven"].widget.attrs)

    def test_joined_leave_keeps_both_notes(self):
        v = Vraboten.objects.create(ime="А", prezime="Б", smena_id=1)
        for d, note in ((1, "решение 11"), (3, "решение 12")):
            Otsustvo.objects.create(vraboten=v, vid="GO", od=date(2027, 3, d), do=date(2027, 3, d), zabeleska=note)
        days.set_day(v, date(2027, 3, 2), "GO")
        o = Otsustvo.objects.get()
        self.assertEqual((o.od.day, o.do.day, o.zabeleska), (1, 3, "решение 11; решение 12"))

    def test_swap_remembers_the_shift_of_that_day(self):
        a = Vraboten.objects.create(ime="А", prezime="Б", smena_id=1)
        b = Vraboten.objects.create(ime="В", prezime="Г", smena_id=2)
        days.set_shift(a, 3, date(2027, 2, 1))
        z = days.swap(a, b, "den", date(2027, 1, 1), "x")  # shift 1 works the day, shift 2 the night
        self.assertEqual((z.smena_prv, z.smena_vtor), (1, 2))
