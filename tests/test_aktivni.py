from datetime import timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts import roles
from aktivni.models import AktivenPozar
from codebooks.importer import compare_or_import
from core.middleware import CSP
from p1.models import Pozar

from .helpers import login_fully, make_user
from .test_p1 import P1Base, form_data


def fire(**kw):
    now = timezone.now()
    values = {"opis": "Тест пожар", "vid": "objekt", "lat": "41.995", "lng": "21.430", "prijaven": now - timedelta(hours=1),
              "adresa": "ул. Тест 5", "opstina_id": 8}
    values.update(kw)
    return AktivenPozar.objects.create(**values)


def post_data(**kw):
    data = {"opis": "Чад од покрив", "vid": "objekt", "lat": "41.995000", "lng": "21.430000", "adresa": "ул. Тест 9",
            "opstina": "8", "prijaven": timezone.localtime(timezone.now() - timedelta(minutes=20)).strftime("%d.%m.%Y %H:%M"),
            "lokaliziran": "", "likvidiran": "", "smena": "1", "pozarnikari": "6", "vozila": "Стара 3та\nНова цистерна", "rakovodi": "Тест"}
    data.update(kw)
    return data


class FireBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        compare_or_import(apply=True)
        cls.admin = make_user("admin", roles=[roles.ADMINISTRATOR], is_staff=True)
        cls.leader = make_user("komandir", roles=[roles.SHIFT_LEADER], smena_id=1)
        cls.writer = make_user("vnes", roles=[roles.DATA_ENTRY])
        cls.reader = make_user("citac", roles=[roles.READ_ONLY])


class AccessTests(FireBase):
    def test_everyone_with_a_role_sees_the_map_but_only_leaders_edit(self):
        f = fire()
        for user, can_edit in ((self.reader, False), (self.writer, False), (self.leader, True), (self.admin, True)):
            login_fully(self.client, user)
            self.assertEqual(self.client.get(reverse("aktivni:karta")).status_code, 200)
            self.assertEqual(self.client.get(reverse("aktivni:detali", args=[f.pk])).status_code, 200)
            self.assertEqual(self.client.get(reverse("aktivni:nov")).status_code, 200 if can_edit else 403, user)
            self.assertEqual(self.client.post(reverse("aktivni:status", args=[f.pk]), {"status": "lokaliziran"}).status_code,
                             302 if can_edit else 403)

    def test_only_admin_deletes(self):
        f = fire()
        login_fully(self.client, self.leader)
        self.assertEqual(self.client.post(reverse("aktivni:izbrisi", args=[f.pk])).status_code, 403)
        login_fully(self.client, self.admin)
        self.client.post(reverse("aktivni:izbrisi", args=[f.pk]))
        self.assertFalse(AktivenPozar.objects.exists())

    def test_user_without_role_sees_nothing(self):
        login_fully(self.client, make_user("nobody"))
        self.assertEqual(self.client.get(reverse("aktivni:karta")).status_code, 403)
        self.assertNotContains(self.client.get(reverse("core:home")), "Активни пожари")

    def test_nothing_loaded_from_outside(self):
        self.assertNotIn("http", CSP)  # the map comes from this server


class FormTests(FireBase):
    def setUp(self):
        login_fully(self.client, self.leader)

    def test_new_fire_defaults_to_the_shift_on_duty_and_saves(self):
        r = self.client.get(reverse("aktivni:nov"))
        self.assertIsNotNone(r.context["form"].initial.get("smena"))
        r = self.client.post(reverse("aktivni:nov"), post_data())
        f = AktivenPozar.objects.get()
        self.assertRedirects(r, reverse("aktivni:detali", args=[f.pk]))
        self.assertEqual((f.created_by, f.status, f.pozarnikari, f.vozila), (self.leader, "aktiven", 6, "Стара 3та\nНова цистерна"))
        self.assertEqual(f.vozila_list, ["Стара 3та", "Нова цистерна"])
        self.assertContains(self.client.get(reverse("aktivni:karta")), "возила: Стара 3та, Нова цистерна")

    def test_point_outside_skopje_is_refused(self):
        r = self.client.post(reverse("aktivni:nov"), post_data(lat="41.1170", lng="20.8016"))  # Ohrid
        self.assertContains(r, "надвор од подрачјето на Скопје")
        r = self.client.post(reverse("aktivni:nov"), post_data(lat="", lng=""))
        self.assertContains(r, "Означете го местото на картата")
        self.assertFalse(AktivenPozar.objects.exists())

    def test_times_must_follow_each_other_and_not_be_in_the_future(self):
        fmt = lambda d: timezone.localtime(d).strftime("%d.%m.%Y %H:%M")  # noqa: E731
        now = timezone.now()
        r = self.client.post(reverse("aktivni:nov"), post_data(lokaliziran=fmt(now - timedelta(hours=2))))
        self.assertContains(r, "Не може пред пријавата")
        r = self.client.post(reverse("aktivni:nov"), post_data(lokaliziran=fmt(now - timedelta(minutes=5)),
                                                               likvidiran=fmt(now - timedelta(minutes=10))))
        self.assertContains(r, "Не може пред локализирањето")
        r = self.client.post(reverse("aktivni:nov"), post_data(prijaven=fmt(now + timedelta(hours=1))))
        self.assertContains(r, "во иднина")
        self.assertFalse(AktivenPozar.objects.exists())

    def test_status_buttons(self):
        f = fire()
        self.client.post(reverse("aktivni:status", args=[f.pk]), {"status": "lokaliziran"})
        f.refresh_from_db()
        self.assertEqual(f.status, "lokaliziran")
        self.client.post(reverse("aktivni:status", args=[f.pk]), {"status": "likvidiran"})
        f.refresh_from_db()
        self.assertEqual(f.status, "likvidiran")
        first = f.likvidiran
        self.client.post(reverse("aktivni:status", args=[f.pk]), {"status": "likvidiran"})  # a second click changes nothing
        f.refresh_from_db()
        self.assertEqual(f.likvidiran, first)

    def test_extinguished_now_also_sets_localised(self):
        f = fire()
        self.client.post(reverse("aktivni:status", args=[f.pk]), {"status": "likvidiran"})
        f.refresh_from_db()
        self.assertEqual(f.lokaliziran, f.likvidiran)


class MapTests(FireBase):
    def test_map_shows_burning_and_recent_fires_only(self):
        now = timezone.now()
        burning = fire()
        recent = fire(lokaliziran=now - timedelta(hours=3), likvidiran=now - timedelta(hours=2), prijaven=now - timedelta(hours=4))
        old = fire(lokaliziran=now - timedelta(days=3), likvidiran=now - timedelta(days=3), prijaven=now - timedelta(days=3))
        login_fully(self.client, self.reader)
        data = self.client.get(reverse("aktivni:podatoci")).json()
        self.assertEqual([p["id"] for p in data["points"]], [burning.pk, recent.pk])  # burning first
        self.assertEqual(data["active"], 1)
        self.assertNotIn(old.pk, [p["id"] for p in data["points"]])
        self.assertContains(self.client.get(reverse("aktivni:istorija")), "ул. Тест 5", count=3)

    def test_menu_and_home_show_the_count(self):
        fire()
        fire()
        login_fully(self.client, self.reader)
        r = self.client.get(reverse("core:home"))
        self.assertContains(r, 'class="nav-count"')
        self.assertContains(r, "ул. Тест 5, Центар", count=2)

    def test_description_is_escaped(self):
        fire(opis="<script>alert(1)</script>", adresa="<b>x</b>")
        login_fully(self.client, self.reader)
        html = self.client.get(reverse("aktivni:podatoci")).json()["html"]
        self.assertNotIn("<script>alert", html)
        self.assertNotIn("<b>x</b>", html)


class SheetFromFireTests(P1Base):
    @classmethod
    def setUpTestData(cls):
        compare_or_import(apply=True)
        cls.leader = make_user("komandir", roles=[roles.SHIFT_LEADER], smena_id=1)

    def test_new_p1_is_filled_from_the_fire_and_linked_on_save(self):
        now = timezone.now()
        f = fire(lokaliziran=now - timedelta(minutes=30), likvidiran=now - timedelta(minutes=10))
        login_fully(self.client, self.leader)
        r = self.client.get(reverse("p1:nov") + f"?aktiven={f.pk}")
        initial = r.context["form"].initial
        self.assertEqual((initial["ulica_broj"], initial["opstina"]), ("ул. Тест 5", 8))
        self.assertEqual(initial["pozar_likvidiran"], f.likvidiran)
        self.assertContains(r, "преземени од")
        r = self.client.post(reverse("p1:nov") + f"?aktiven={f.pk}", form_data())
        self.assertEqual(r.status_code, 302)
        f.refresh_from_db()
        self.assertEqual(f.p1, Pozar.objects.get())
        self.assertContains(self.client.get(reverse("aktivni:detali", args=[f.pk])), "лист П-1 1/2026")

    def test_open_space_fire_goes_to_p2_and_bad_ids_are_ignored(self):
        f = fire(vid="otvoren")
        self.assertEqual(f.sheet_app, "p2")
        login_fully(self.client, self.leader)
        for bad in ("abc", "999999"):
            r = self.client.get(reverse("p1:nov") + f"?aktiven={bad}")
            self.assertEqual(r.status_code, 200)
            self.assertEqual(r.context["form"].initial["ulica_broj"], "")
        r = self.client.get(reverse("p2:nov") + f"?aktiven={f.pk}")
        self.assertEqual(r.context["form"].initial["pobliska_lokacija"], "ул. Тест 5")


NOMINATIM_STREET = {"name": "", "address": {"road": "Улица Македонија", "house_number": "11", "suburb": "Центар",
                                            "municipality": "Општина Центар", "city": "Скопје"}}
NOMINATIM_FIELD = {"name": "", "address": {"village": "Чучер", "municipality": "Општина Чучер-Сандево"}}


@override_settings(ADDRESS_LOOKUP=True)
class AddressLookupTests(FireBase):
    def setUp(self):
        from django.core.cache import cache

        cache.clear()

    def test_street_and_municipality(self):
        from aktivni.geocode import describe

        self.assertEqual(describe(NOMINATIM_STREET), {"adresa": "Улица Македонија 11", "opstina": 8})
        self.assertEqual(describe(NOMINATIM_FIELD), {"adresa": "Чучер", "opstina": 17})
        self.assertEqual(describe({"address": {}}), {"adresa": "", "opstina": None})

    def test_endpoint_fills_from_the_service_and_remembers_the_answer(self):
        from unittest import mock

        login_fully(self.client, self.leader)
        url = reverse("aktivni:adresa")
        with mock.patch("aktivni.geocode._fetch", return_value=NOMINATIM_STREET) as fetch:
            for _ in range(2):
                r = self.client.get(url, {"lat": "41.992350", "lng": "21.424120"})
                self.assertEqual(r.json(), {"adresa": "Улица Македонија 11", "opstina": 8})
            self.assertEqual(fetch.call_count, 1)  # second answer from the cache

    def test_service_down_and_bad_points(self):
        from unittest import mock

        login_fully(self.client, self.leader)
        url = reverse("aktivni:adresa")
        with mock.patch("aktivni.geocode._fetch", side_effect=OSError("timeout")):
            r = self.client.get(url, {"lat": "41.99", "lng": "21.43"})
        self.assertEqual((r.status_code, r.json()), (503, {"error": "unavailable"}))
        with mock.patch("aktivni.geocode._fetch") as fetch:
            self.assertEqual(self.client.get(url, {"lat": "41.117", "lng": "20.80"}).status_code, 400)  # Ohrid
            self.assertEqual(self.client.get(url, {"lat": "x"}).status_code, 400)
            fetch.assert_not_called()

    def test_only_people_who_add_fires_may_ask(self):
        login_fully(self.client, self.reader)
        self.assertEqual(self.client.get(reverse("aktivni:adresa"), {"lat": "41.99", "lng": "21.43"}).status_code, 403)


class SquadOnDutyTests(FireBase):
    """Anchor 01.01.2027: shift 1 on day duty that day (smeni demo); the cycle repeats every 4 days."""

    def setUp(self):
        from datetime import date

        from smeni.models import Postavki, Smena, Vraboten

        p = Postavki.current()
        p.anchor = date(2027, 1, 1)
        p.save()
        self.v = [Vraboten.objects.create(sluzben_broj=f"T{i}", ime="Тест", prezime=str(i), smena_id=1) for i in range(5)]
        s = Smena.objects.get(broj=1)
        s.komandir = self.v[0]
        s.save()

    def at(self, text):
        from datetime import datetime

        return timezone.make_aware(datetime.strptime(text, "%Y-%m-%d %H:%M"))

    def test_day_shift_with_commander_and_absences(self):
        from datetime import date

        from aktivni.duty import on_duty
        from smeni.models import Otsustvo

        Otsustvo.objects.create(vraboten=self.v[1], vid="GO", od=date(2027, 1, 1), do=date(2027, 1, 3))
        d = on_duty(self.at("2027-01-01 10:00"))
        self.assertEqual((d["smena"], d["smena_vid"], d["rakovodi"]), (1, "дневна", "Тест 0"))
        self.assertEqual((d["vo_smena"], d["otsutni"], d["prisutni"]), (5, 1, 4))
        self.assertIn("4 од 5 пожарникари на работа, 1 на отсуство", d["text"])

    def test_night_after_midnight_belongs_to_the_previous_day(self):
        from aktivni.duty import on_duty
        from smeni import raspored

        from datetime import date

        d = on_duty(self.at("2027-01-02 03:00"))
        self.assertEqual(d["smena"], raspored.day_plan(date(2027, 1, 1), date(2027, 1, 1)).night)
        self.assertEqual(d["smena_vid"], "ноќна")

    def test_endpoint_and_new_form(self):
        login_fully(self.client, self.leader)
        r = self.client.get(reverse("aktivni:dezurna"), {"vreme": "01.01.2027 10:00"})
        self.assertEqual((r.json()["smena"], r.json()["rakovodi"]), (1, "Тест 0"))
        self.assertEqual(self.client.get(reverse("aktivni:dezurna"), {"vreme": "утре"}).status_code, 400)
        login_fully(self.client, self.reader)
        self.assertEqual(self.client.get(reverse("aktivni:dezurna"), {"vreme": "01.01.2027 10:00"}).status_code, 403)


class OfflineMapTests(FireBase):
    def test_tiles_from_this_server(self):
        from aktivni.views import MAP_FILE

        login_fully(self.client, self.reader)
        if not MAP_FILE.exists():
            self.skipTest("map file not downloaded (deploy/fetch_map.py)")
        r = self.client.get(reverse("aktivni:tile", args=[12, 2291, 1520]))  # central Skopje
        self.assertEqual((r.status_code, r["Content-Type"]), (200, "application/x-protobuf"))
        self.assertGreater(len(r.content), 1000)
        self.assertEqual(self.client.get(reverse("aktivni:tile", args=[12, 100, 100])).status_code, 204)  # not Skopje
        self.client.logout()
        self.assertEqual(self.client.get(reverse("aktivni:tile", args=[12, 2291, 1520])).status_code, 302)

    def test_address_lookup_off_by_default(self):
        login_fully(self.client, self.leader)
        self.assertEqual(self.client.get(reverse("aktivni:adresa"), {"lat": "41.99", "lng": "21.43"}).status_code, 404)
        self.assertNotContains(self.client.get(reverse("aktivni:nov")), "data-geocode")


class TypedAddressTests(FireBase):
    """Typing the address moves the pin: found in the list on this PC (aktivni/map/adresi.json), nothing sent out."""

    def setUp(self):
        from aktivni.adresi import FILE

        if not FILE.exists():
            self.skipTest("address list not built (deploy/build_addresses.py)")

    def test_search(self):
        from aktivni.adresi import search

        first = search("ул. Партизански одреди 101")[0]
        self.assertEqual(first["label"], "Булевар Партизански одреди 101")
        self.assertTrue(first["exact"] and first["street"])
        self.assertTrue(41.95 < first["lat"] < 42.05 and 21.3 < first["lng"] < 21.5)
        self.assertEqual(search("partizanski odredi 101")[0]["label"], first["label"])  # Latin letters
        near = search("Партизански одреди 99999")[0]  # a number the map does not have: nearest one, said so
        self.assertFalse(near["exact"])
        self.assertTrue(any(r["label"] == "Карпош" for r in search("Карпош")))
        self.assertTrue(search("Партизански одреди 113а")[0]["exact"])  # stored as "113A" by OpenStreetMap
        self.assertTrue(search("Илинденска 18-1")[0]["exact"])  # stored as "18-1"
        self.assertEqual(search("ул."), [])
        self.assertEqual(search("qqqqzzzz"), [])

    def test_endpoint(self):
        url = reverse("aktivni:najdi")
        login_fully(self.client, self.leader)
        r = self.client.get(url, {"q": "Кеј 13 Ноември"})
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.json()["results"][0]["label"], "Кеј 13-ти Ноември")
        self.assertContains(self.client.get(reverse("aktivni:nov")), f'data-find="{url}"')
        self.client.logout()
        login_fully(self.client, self.reader)  # sees fires, does not enter them
        self.assertEqual(self.client.get(url, {"q": "Карпош"}).status_code, 403)
