"""Telegram bot: a new fire goes to its shift's group with a pin (tested against a fake Telegram server)."""

import json
import threading
from datetime import timedelta
from unittest import mock
from http.server import BaseHTTPRequestHandler, HTTPServer
from io import StringIO

from django.core.management import CommandError, call_command
from django.test import override_settings
from django.urls import reverse

from aktivni import telegram
from aktivni.models import AktivenPozar
from smeni.models import Smena

from .helpers import login_fully
from .test_aktivni import FireBase, fire, post_data


class FakeTelegram(BaseHTTPRequestHandler):
    calls = []
    answer = None  # (status, body) for the next call, else ok

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        method = self.path.rsplit("/", 1)[1]
        FakeTelegram.calls.append((self.path, method, body))
        status, data = FakeTelegram.answer or (200, None)
        FakeTelegram.answer = None
        if data is None:
            result = {"getMe": {"username": "bppz_test_bot", "first_name": "БППЗ"},
                      "getUpdates": [{"update_id": 1, "my_chat_member": {"chat": {"id": -1001, "type": "supergroup",
                                                                                  "title": "Смена 1"}}}]}
            data = {"ok": True, "result": result.get(method, {"message_id": 77})}
        out = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *args):
        pass


class TelegramBase(FireBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.server = HTTPServer(("127.0.0.1", 0), FakeTelegram)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.settings_ = override_settings(TELEGRAM_BOT_TOKEN="123:TEST", TELEGRAM_BACKGROUND=False,
                                          TELEGRAM_API_BASE=f"http://127.0.0.1:{cls.server.server_port}")
        cls.settings_.enable()

    @classmethod
    def tearDownClass(cls):
        cls.settings_.disable()
        cls.server.shutdown()
        cls.server.server_close()
        super().tearDownClass()

    def setUp(self):
        FakeTelegram.calls = []
        FakeTelegram.answer = None
        Smena.objects.filter(broj=1).update(telegram_chat_id="-1001")


class SendTests(TelegramBase):
    def test_new_fire_goes_to_its_shift_group_with_pin(self):
        login_fully(self.client, self.leader)
        with self.captureOnCommitCallbacks(execute=True):
            r = self.client.post(reverse("aktivni:nov"), post_data(smena="1", opis="Гори покрив <b>"))
        f = AktivenPozar.objects.get()
        self.assertRedirects(r, reverse("aktivni:detali", args=[f.pk]), fetch_redirect_response=False)
        (path1, m1, msg), (_, m2, pin) = FakeTelegram.calls
        self.assertEqual((m1, m2), ("sendMessage", "sendLocation"))
        self.assertIn("/bot123:TEST/", path1)
        self.assertEqual(msg["chat_id"], "-1001")
        self.assertIn("НОВ ПОЖАР: Објект", msg["text"])
        self.assertIn("Гори покрив &lt;b&gt;", msg["text"])  # the description is escaped
        self.assertIn("Стара 3та, Нова цистерна", msg["text"])
        self.assertIn(f"/aktivni/{f.pk}/", msg["text"])
        self.assertEqual((pin["latitude"], pin["longitude"]), (41.995, 21.43))
        self.assertEqual(pin["reply_parameters"]["message_id"], 77)
        f.refresh_from_db()
        self.assertTrue(f.telegram.startswith("Испратено"))
        self.assertContains(self.client.get(reverse("aktivni:detali", args=[f.pk])), "Испратено во Telegram")

    def test_edits_and_status_changes_are_not_sent(self):
        f = fire(smena_id=1)
        login_fully(self.client, self.leader)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("aktivni:uredi", args=[f.pk]),
                             post_data(smena="1", loaded_version=f.updated_at.isoformat()))
            self.client.post(reverse("aktivni:status", args=[f.pk]), {"status": "likvidiran"})
        self.assertEqual(FakeTelegram.calls, [])

    def test_shift_without_group_or_telegram_down(self):
        Smena.objects.filter(broj=1).update(telegram_chat_id="")
        f = fire(smena_id=1)
        self.assertIn("нема поставено Telegram група", telegram.send_fire(f))
        Smena.objects.filter(broj=1).update(telegram_chat_id="-1001")
        FakeTelegram.answer = (403, {"ok": False, "description": "Forbidden: bot was kicked from the group chat"})
        f = AktivenPozar.objects.select_related("smena").get(pk=f.pk)
        self.assertIn("bot was kicked", telegram.send_fire(f))
        with override_settings(TELEGRAM_API_BASE="http://127.0.0.1:9"):  # nothing listens: Telegram unreachable
            self.assertIn("Telegram не одговара", telegram.send_fire(f))

    def test_group_moved_to_supergroup_is_followed(self):
        f = fire(smena_id=1)
        FakeTelegram.answer = (400, {"ok": False, "description": "group chat was upgraded to a supergroup chat",
                                     "parameters": {"migrate_to_chat_id": -100999}})
        self.assertTrue(telegram.send_fire(AktivenPozar.objects.select_related("smena").get(pk=f.pk)).startswith("Испратено"))
        self.assertEqual(Smena.objects.get(broj=1).telegram_chat_id, "-100999")
        self.assertEqual(FakeTelegram.calls[-1][2]["chat_id"], "-100999")

    def test_send_again_button(self):
        f = fire(smena_id=1)
        login_fully(self.client, self.reader)
        self.assertEqual(self.client.post(reverse("aktivni:telegram", args=[f.pk])).status_code, 403)
        login_fully(self.client, self.leader)
        self.assertContains(self.client.get(reverse("aktivni:detali", args=[f.pk])), "Испрати сега")
        self.client.post(reverse("aktivni:telegram", args=[f.pk]))
        self.assertEqual([c[1] for c in FakeTelegram.calls], ["sendMessage", "sendLocation"])


class ReviewFixTests(TelegramBase):
    def test_pending_then_no_double_send(self):
        f = fire(smena_id=1)
        with self.captureOnCommitCallbacks(execute=False):
            telegram.send_after_save(f)  # marked first; the send itself waits for the commit
        f.refresh_from_db()
        self.assertTrue(f.telegram.startswith("Се испраќа"))
        login_fully(self.client, self.leader)
        page = self.client.get(reverse("aktivni:detali", args=[f.pk]))
        self.assertNotContains(page, "Испрати сега")  # on its way: no button to send it twice
        self.client.post(reverse("aktivni:telegram", args=[f.pk]))
        self.assertEqual(FakeTelegram.calls, [])
        AktivenPozar.objects.filter(pk=f.pk).update(telegram_pocetok=f.telegram_pocetok - timedelta(minutes=5))
        self.assertContains(self.client.get(reverse("aktivni:detali", args=[f.pk])), "Испрати сега")  # stuck: offered

    def test_message_sent_but_pin_failed(self):
        f = AktivenPozar.objects.select_related("smena").get(pk=fire(smena_id=1).pk)
        calls = []
        real = telegram.call

        def flaky(method, **params):
            calls.append(method)
            if method == "sendLocation":
                raise telegram.TelegramError("Bad Request: wrong latitude")
            return real(method, **params)
        with mock.patch.object(telegram, "call", flaky):
            self.assertTrue(telegram.send_fire(f).startswith("Испратено без пин"))
        self.assertEqual(calls, ["sendMessage", "sendLocation"])

    def test_long_description_is_cut(self):
        f = fire(smena_id=1, opis="а" * 6000)
        text = telegram.message_text(f)
        self.assertLess(len(text), 4096)
        self.assertIn("целиот опис е во системот", text)

    def test_answer_that_is_not_json(self):
        class NotJson(FakeTelegram):
            def do_POST(self):
                self.rfile.read(int(self.headers["Content-Length"]))
                self.send_response(200)
                self.send_header("Content-Length", "14")
                self.end_headers()
                self.wfile.write(b"<html>proxy</h")
        server = HTTPServer(("127.0.0.1", 0), NotJson)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        try:
            with override_settings(TELEGRAM_API_BASE=f"http://127.0.0.1:{server.server_port}"):
                f = AktivenPozar.objects.select_related("smena").get(pk=fire(smena_id=1).pk)
                self.assertIn("неочекуван одговор", telegram.send_fire(f))
        finally:
            server.shutdown()
            server.server_close()


class CommandTests(TelegramBase):
    def run_cmd(self, *args):
        out = StringIO()
        call_command("telegram", *args, stdout=out)
        return out.getvalue()

    def test_setup_commands(self):
        self.assertIn("@bppz_test_bot", self.run_cmd("check"))
        self.assertIn("-1001   Смена 1", self.run_cmd("groups"))
        self.run_cmd("set", "2", "-1002")
        self.assertEqual(Smena.objects.get(broj=2).telegram_chat_id, "-1002")
        with self.assertRaises(CommandError):
            self.run_cmd("set", "2", "not-a-number")
        self.assertIn("Test message sent", self.run_cmd("test", "2"))
        self.assertEqual(FakeTelegram.calls[-1][2]["chat_id"], "-1002")


class SetupWizardTests(TelegramBase):
    def run_setup(self, *answers):
        out = StringIO()
        with mock.patch("builtins.input", side_effect=list(answers)):
            call_command("telegram", "setup", stdout=out)
        return out.getvalue()

    def test_links_group_to_shift_and_tests_the_shift_on_duty(self):
        from django.utils import timezone

        from aktivni.duty import on_duty

        Smena.objects.update(telegram_chat_id="")
        now = on_duty(timezone.now())["smena"]
        out = self.run_setup(str(now))  # the one group the bot is in (fake: -1001) is the shift on duty
        self.assertEqual(Smena.objects.get(broj=now).telegram_chat_id, "-1001")
        self.assertIn("Test message sent", out)
        sent = FakeTelegram.calls[-1]
        self.assertEqual((sent[1], sent[2]["chat_id"]), ("sendMessage", "-1001"))
        self.assertIn("Сега на должност е", sent[2]["text"])

    def test_group_moved_to_another_shift_and_no_test_when_duty_has_no_group(self):
        from django.utils import timezone

        from aktivni.duty import on_duty

        now = on_duty(timezone.now())["smena"]
        other = 1 if now != 1 else 2
        Smena.objects.update(telegram_chat_id="")
        Smena.objects.filter(broj=now).update(telegram_chat_id="-1001")
        out = self.run_setup(str(other))  # the group was the duty shift's, now it is another shift's
        self.assertEqual(Smena.objects.get(broj=other).telegram_chat_id, "-1001")
        self.assertEqual(Smena.objects.get(broj=now).telegram_chat_id, "")
        self.assertIn("no test sent", out)

    def test_wrong_answer_and_enter_keep_things(self):
        self.run_setup("7")
        self.assertEqual(Smena.objects.get(broj=1).telegram_chat_id, "-1001")  # unchanged (set in setUp)
        self.run_setup("")
        self.assertEqual(Smena.objects.get(broj=1).telegram_chat_id, "-1001")


class CommandLineTests(TelegramBase):
    """As on the server (bppz-telegram): through manage.py, so Django's own system checks run first."""

    def test_with_system_checks(self):
        out = StringIO()
        call_command("telegram", "check", skip_checks=False, stdout=out)
        self.assertIn("@bppz_test_bot", out.getvalue())


@override_settings(TELEGRAM_BOT_TOKEN="")  # also when the PC's .env has a token
class OffWithoutTokenTests(FireBase):
    def test_nothing_sent_or_shown_without_token(self):
        login_fully(self.client, self.leader)
        with self.captureOnCommitCallbacks(execute=True):
            self.client.post(reverse("aktivni:nov"), post_data())
        f = AktivenPozar.objects.get()
        self.assertEqual(f.telegram, "")
        self.assertNotContains(self.client.get(reverse("aktivni:detali", args=[f.pk])), "Telegram")
        with self.assertRaises(CommandError):
            call_command("telegram", "check")
