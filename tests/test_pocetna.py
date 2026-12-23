"""The home page: what is happening now, for each role, and its own refresh every 30 seconds."""

from datetime import datetime, timedelta
from unittest import mock

from django.contrib.sessions.models import Session
from django.urls import reverse
from django.utils import timezone

from accounts import roles
from aktivni.models import AktivenPozar
from smeni.models import Vraboten
from vozila.models import Izlez, Vozilo

from .helpers import login_fully, make_user
from .test_aktivni import FireBase, fire

HOME, BOARD = reverse("core:home"), reverse("core:board")


class HomeTests(FireBase):
    def test_each_role_opens_the_home_page_and_its_refresh(self):
        fire()
        for user in (self.admin, self.leader, self.writer, self.reader):
            login_fully(self.client, user)
            page, data = self.client.get(HOME), self.client.get(BOARD).json()
            self.assertEqual(set(data["parts"]), {"now", "duty", "fires", "vehicles", "todo"})
            for name in data["parts"]:
                self.assertContains(page, f'id="part-{name}"')
            self.assertEqual(len(data["points"]), 1)
            can_edit = user in (self.admin, self.leader)
            (self.assertContains if can_edit else self.assertNotContains)(page, "Пријави пожар")
            (self.assertContains if can_edit else self.assertNotContains)(page, 'value="lokaliziran"')

    def test_no_role_sees_nothing_of_the_brigade(self):
        fire()
        login_fully(self.client, make_user("nikoj"))
        page = self.client.get(HOME)
        self.assertContains(page, "Немате доделена улога")
        self.assertNotContains(page, "Тест 5")
        data = self.client.get(BOARD).json()
        self.assertEqual((set(data["parts"]), data["points"]), ({"now"}, []))
        self.client.logout()
        self.assertEqual(self.client.get(BOARD).status_code, 302)

    def test_how_many_are_at_work_only_for_those_who_enter_fires(self):
        for n in range(1, 5):
            Vraboten.objects.create(ime="Тест", prezime=f"Лице{n}", smena_id=n, rabotno_mesto="Пожарникар")
        for user, shown in ((self.leader, True), (self.writer, False), (self.reader, False)):
            login_fully(self.client, user)
            (self.assertContains if shown else self.assertNotContains)(self.client.get(HOME), "на работа")

    def test_shift_through_the_day_and_after_midnight(self):
        at = lambda d, h: timezone.make_aware(datetime(2026, 3, d, h, 30))
        seen = {}
        for d, h in ((10, 12), (10, 20), (11, 3)):
            with mock.patch("core.views.timezone.now", return_value=at(d, h)):
                login_fully(self.client, self.admin)  # a login of that moment: an earlier one has run out
                page = self.client.get(HOME)
            duty = seen[d, h] = page.context["duty"]
            self.assertContains(page, f'duty-now s{duty["shift"].broj}')
            self.assertEqual((duty["until"], duty["tomorrow"]), ("19:00", False) if h == 12 else ("07:00", h == 20))
            self.assertEqual(duty["started"].day, 10)
        self.assertEqual(seen[10, 12]["next"], seen[10, 20]["shift"])
        self.assertEqual(seen[10, 20]["shift"], seen[11, 3]["shift"])

    def test_localised_from_the_home_page_stays_there(self):
        f = fire()
        login_fully(self.client, self.leader)
        url = reverse("aktivni:status", args=[f.pk])
        self.assertRedirects(self.client.post(url, {"status": "lokaliziran", "nazad": "pocetna"}), HOME)
        f.refresh_from_db()
        self.assertEqual(f.status, AktivenPozar.Status.LOKALIZIRAN)
        self.assertContains(self.client.get(HOME), 'value="likvidiran"')
        # Extinguished: on to the fire, where the sheet for it is offered.
        self.assertRedirects(self.client.post(url, {"status": "likvidiran", "nazad": "pocetna"}), reverse("aktivni:detali", args=[f.pk]))
        self.assertContains(self.client.get(HOME), "Нема активни пожари.")

    def test_vehicles_out_and_back(self):
        v, old = Vozilo.objects.create(ime="Стара 3та"), Vozilo.objects.create(ime="Нова цистерна")
        Vozilo.objects.create(ime="Комбе"), Vozilo.objects.create(ime="Расходувано", aktivno=False)
        t = Izlez.objects.create(vozilo=v, trgna=timezone.now() - timedelta(hours=1))
        Izlez.objects.create(vozilo=old, trgna=timezone.now() - timedelta(days=3))
        login_fully(self.client, self.leader)
        page = self.client.get(HOME)
        self.assertEqual([x.vozilo.ime for x in page.context["out"]], ["Нова цистерна", "Стара 3та"])
        self.assertEqual([x.ime for x in page.context["in_station"]], ["Комбе"])
        self.assertContains(page, "Се врати</button>", count=1)
        self.assertContains(page, "Внеси време</a>", count=1)  # out for days: the time of return is typed
        self.assertRedirects(self.client.post(reverse("vozila:izlez_vrati", args=[t.pk]), {"nazad": "pocetna"}), HOME)
        t.refresh_from_db()
        self.assertIsNotNone(t.vrati)

    def test_many_vehicles_and_fires_stay_short(self):
        for n in range(8):
            Vozilo.objects.create(ime=f"Возило {n}")
        for n in range(6):
            fire(adresa=f"ул. Проба {n}")
        login_fully(self.client, self.reader)
        page = self.client.get(HOME)
        self.assertContains(page, "Во станица (8): Возило 0, Возило 1")
        self.assertContains(page, "Сите 6 активни пожари")
        self.assertEqual((len(page.context["fires"]), len(page.context["points"])), (4, 6))

    def test_refresh_does_not_keep_the_login(self):
        login_fully(self.client, self.reader)
        self.client.get(HOME)
        soon = timezone.now() + timedelta(minutes=5)
        Session.objects.update(expire_date=soon)
        r = self.client.get(BOARD)
        self.assertEqual(r.status_code, 200)
        self.assertNotIn("sessionid", r.cookies)
        self.assertEqual(Session.objects.get().expire_date, soon)
        self.client.get(HOME)  # opening a page is activity
        self.assertGreater(Session.objects.get().expire_date, soon)


class ShiftCalendarTests(FireBase):
    def test_every_day_is_a_link_under_its_weekday(self):
        login_fully(self.client, self.reader)
        page = self.client.get("/smeni/?godina=2026&mesec=12")
        self.assertEqual(len(page.context["blank"]), 1)  # 1 December 2026 is a Tuesday
        self.assertContains(page, 'class="cal-day', count=31)
        self.assertContains(page, "/smeni/den/?datum=2026-12-31")
