"""Active fires: defects found in the check of 23.12.2026 stay fixed."""

import json
import socket
import threading
from datetime import timedelta
from unittest import mock

from django.db import connection
from django.test import TransactionTestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from aktivni import adresi, telegram
from aktivni.models import AktivenPozar
from smeni.models import Smena

from .helpers import login_fully, make_user
from .test_aktivni import FireBase, fire, post_data
from .test_telegram import FakeTelegram, TelegramBase


class FireTests(FireBase):
    def setUp(self):
        login_fully(self.client, self.leader)

    def test_fire_without_municipality_or_address(self):
        for adresa in ("", "Кај мостот"):
            f = fire(adresa=adresa, opstina=None)
            for name, args in (("karta", []), ("podatoci", []), ("istorija", []), ("detali", [f.pk]), ("uredi", [f.pk])):
                self.assertEqual(self.client.get(reverse(f"aktivni:{name}", args=args)).status_code, 200, name)

    def test_double_click_saves_one_fire(self):
        data = post_data()
        first, second = (self.client.post(reverse("aktivni:nov"), data) for _ in range(2))
        f = AktivenPozar.objects.get()
        self.assertEqual({first.url, second.url}, {reverse("aktivni:detali", args=[f.pk])})
        self.client.post(reverse("aktivni:nov"), {**data, "adresa": "Друго место"})  # another fire is another fire
        self.assertEqual(AktivenPozar.objects.count(), 2)

    def test_extinguished_after_a_localised_time_typed_ahead(self):
        ahead = timezone.now() + timedelta(minutes=4)
        f = fire(lokaliziran=ahead)
        self.client.post(reverse("aktivni:status", args=[f.pk]), {"status": "likvidiran"})
        f.refresh_from_db()
        self.assertEqual(f.likvidiran, ahead)

    def test_status_button_leaves_other_fields_alone(self):
        f = fire(smena_id=1)
        save = AktivenPozar.save

        def changed_meanwhile(self_, *args, **kwargs):
            AktivenPozar.objects.filter(pk=f.pk).update(adresa="Нова адреса", telegram="Испратено")
            save(self_, *args, **kwargs)

        with mock.patch.object(AktivenPozar, "save", changed_meanwhile):
            self.client.post(reverse("aktivni:status", args=[f.pk]), {"status": "lokaliziran"})
        f.refresh_from_db()
        self.assertEqual((f.adresa, f.telegram, f.status), ("Нова адреса", "Испратено", "lokaliziran"))

    def test_wrong_year_is_refused(self):
        for when in ("01.01.0001 00:00", "23.12.0026 10:00"):
            r = self.client.post(reverse("aktivni:nov"), post_data(prijaven=when))
            self.assertContains(r, "Проверете ја годината")
        for when in ("01.01.0001 00:00", "31.12.9999 23:59", "\x00"):
            self.assertEqual(self.client.get(reverse("aktivni:dezurna"), {"vreme": when}).status_code, 400)

    def test_repeated_autumn_hour_is_accepted(self):
        r = self.client.post(reverse("aktivni:nov"), post_data(prijaven="25.10.2026 02:10"))
        self.assertEqual(r.status_code, 302, getattr(r, "context", None) and r.context["form"].errors)

    def test_coordinates_as_copied_from_other_maps(self):
        self.client.post(reverse("aktivni:nov"), post_data(lat="41,995", lng="21.430123456789"))
        f = AktivenPozar.objects.get()
        self.assertEqual((str(f.lat), str(f.lng)), ("41.995000", "21.430123"))
        for bad in ("nan", "inf", "1e400", "x"):
            self.assertEqual(self.client.post(reverse("aktivni:nov"), post_data(lat=bad)).status_code, 200)

    def test_squad_shown_after_an_error_is_of_the_time_typed(self):
        r = self.client.post(reverse("aktivni:nov"), post_data(prijaven="02.11.2026 10:00", opis=""))
        self.assertContains(r, "Во 02.11. 10:00 на должност е")
        self.assertNotContains(r, "data-new")  # what was typed is not replaced by the squad on duty

    def test_tile_outside_its_zoom(self):
        self.assertEqual(self.client.get("/aktivni/karta/5/99999/99999.mvt").status_code, 204)


class SearchTests(FireBase):
    def first(self, q):
        found = adresi.search(q)
        self.assertTrue(found, q)
        return found[0]

    def test_number_followed_by_something(self):
        want = self.first("Македонија 11")
        self.assertTrue(want["exact"])
        for q in ("Македонија 11, Центар", "Македонија 11 влез 2", "Македонија 11 стан 4", "Македонија 11 зад маркетот"):
            self.assertEqual(self.first(q), want, q)

    def test_letter_apart_and_no_number(self):
        self.assertTrue(self.first("Партизански одреди 15 а")["label"].endswith("15а"))
        for q in ("Индустриска бб", "Индустриска б.б."):
            self.assertEqual(self.first(q)["label"], "Индустриска")
        self.assertEqual(self.first("11 Октомври")["label"], "11 Октомври")
        self.assertIn("13", self.first("Кеј 13 Ноември")["label"])

    def test_latin_without_marks(self):
        for q, label in (("Dimitrie Cupovski", "Димитрие Чуповски"), ("Aco Sopov", "Ацо Шопов"), ("Dzon Kenedi", "Џон Кенеди"),
                         ("Cair", "Чаир"), ("Goce Delcev", "Булевар Гоце Делчев"), ("Suto Orizari", "Шуто Оризари")):
            self.assertEqual(self.first(q)["label"], label)

    def test_the_street_that_has_the_house_comes_first(self):
        for q in ("Пере Тошев 122", "Панче Неделковски 70", "Крсте Асенов 21"):
            self.assertTrue(self.first(q)["exact"], q)

    def test_numbered_streets(self):
        self.assertTrue(self.first("Улица 4 бр. 16")["exact"])
        self.assertEqual(adresi.search("4"), [])


class TelegramTests(TelegramBase):
    def setUp(self):
        super().setUp()
        login_fully(self.client, self.leader)

    def test_send_again_twice_sends_once(self):
        f = fire(smena_id=1)
        for _ in range(2):
            self.client.post(reverse("aktivni:telegram", args=[f.pk]))
        self.assertEqual([m for _, m, _ in FakeTelegram.calls].count("sendMessage"), 1)

    def test_answer_that_does_not_come(self):
        """Delivered or not is unknown: the page does not say "not sent"."""
        with socket.create_server(("127.0.0.1", 0)) as silent, mock.patch.object(telegram, "TIMEOUT", 0.3), \
                override_settings(TELEGRAM_API_BASE=f"http://127.0.0.1:{silent.getsockname()[1]}"):
            self.assertTrue(telegram.send_fire(fire(smena_id=1)).startswith("Можеби е испратено"))

    def test_error_answer_cut_off(self):
        def cut(self_):
            self_.send_response(502)
            self_.send_header("Content-Length", "500")
            self_.end_headers()
            self_.wfile.write(b'{"ok"')

        with mock.patch.object(FakeTelegram, "do_POST", cut):
            self.assertIn("HTTP 502", telegram.send_fire(fire(smena_id=1)))

    def test_long_vehicle_list_fits_in_a_message(self):
        f = fire(smena_id=1, vozila="\n".join(["Стара 3та"] * 700), opis="х" * 5000)
        self.assertLess(len(telegram.message_text(f, "http://192.168.178.247/aktivni/1/")), 4096)

    def test_setup_enter_after_a_group_was_moved(self):
        """Group A moves from shift 1 to shift 2; Enter for group B (just replaced there) leaves it without a shift,
        and the question says so instead of "keeps 2"."""
        from io import StringIO

        from django.core.management import call_command

        Smena.objects.filter(broj=2).update(telegram_chat_id="-1002")
        asked = []

        def answer(prompt):
            asked.append(prompt)
            return "2" if "-1001" in prompt else ""

        with mock.patch("builtins.input", answer):
            call_command("telegram", "setup", stdout=StringIO())
        self.assertFalse([p for p in asked if "-1002" in p and "keeps" in p])


class AtTheSameTimeTests(TransactionTestCase):
    """Two real requests at once, each with its own database connection."""

    def test_two_clicks_at_once(self):
        from django.core.management import call_command
        from django.test import Client

        call_command("import_codebooks", verbosity=0)
        for n in (1, 2, 3, 4):
            Smena.objects.get_or_create(broj=n, defaults={"naziv": f"Смена {n}"})
        from accounts.roles import SHIFT_LEADER, sync_roles

        sync_roles()
        user, data = make_user("dvoklik", roles=[SHIFT_LEADER], smena_id=1), post_data()
        clients = [Client(), Client()]
        for c in clients:
            login_fully(c, user)
        go = threading.Barrier(2)

        def click(c):
            go.wait()
            try:
                c.post(reverse("aktivni:nov"), data)
            finally:
                connection.close()

        threads = [threading.Thread(target=click, args=(c,)) for c in clients]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(AktivenPozar.objects.count(), 1, json.dumps(data, default=str))


class SharedTests(FireBase):
    def test_nul_in_the_address(self):
        login_fully(self.client, self.admin)
        for name in ("smeni:vraboteni", "smeni:otsustva", "p1:lista", "p2:lista"):
            self.assertEqual(self.client.get(reverse(name) + "?q=%00").status_code, 400, name)

    def test_impossible_year_on_a_sheet(self):
        from core.sheetforms import DT_INPUT_FORMATS, LocalDateTimeField
        from django.core.exceptions import ValidationError

        for when in ("01.01.0001 00:00", "31.12.9999 23:59"):
            with self.assertRaises(ValidationError):
                LocalDateTimeField(input_formats=DT_INPUT_FORMATS).clean(when)
