"""The assistant, tested through the real library against a fake Claude server: what is sent, what is shown, who may."""

import json
import threading
from datetime import date, datetime, timedelta
from decimal import Decimal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from io import BytesIO, StringIO
from zoneinfo import ZoneInfo

from django.core.management import CommandError, call_command
from django.db import InternalError, connection
from django.test import SimpleTestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from openpyxl import load_workbook

from accounts import roles
from asistent import maska, podatoci, razgovor, usluga
from asistent.models import Prasanje
from asistent.templatetags.asistent_tags import odgovor
from audit.models import AuditEntry
from p1.models import Pozar
from smeni import raspored
from smeni.models import Otsustvo, Vraboten
from statistika.reports import BY_KEY
from statistika.views import run
from vozila import izvestaj
from vozila.models import Izlez, Vozilo

from .helpers import login_fully, make_user
from .test_aktivni import FireBase, fire

SK = ZoneInfo("Europe/Skopje")
USAGE = {"input_tokens": 1000, "output_tokens": 100, "cache_creation_input_tokens": 2000, "cache_read_input_tokens": 10000}


def text(t):
    return {"content": [{"type": "text", "text": t}], "stop_reason": "end_turn"}


def use(name, n=1, **given):
    return {"content": [{"type": "thinking", "thinking": "", "signature": "sig"},
                        {"type": "tool_use", "id": f"toolu_{n}", "name": name, "input": given}], "stop_reason": "tool_use"}


class FakeClaude(BaseHTTPRequestHandler):
    calls, answers = [], []

    def reply(self, status, data, headers=None):
        out = json.dumps(data).encode()
        self.send_response(status)
        for name, value in (headers or {}).items():
            self.send_header(name, value)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def do_GET(self):
        status, data = FakeClaude.answers.pop(0) if FakeClaude.answers else (200, {"id": usluga.Claude.model, "type": "model"})
        self.reply(status, data)

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        FakeClaude.calls.append((self.path, dict(self.headers), body))
        a = FakeClaude.answers.pop(0) if FakeClaude.answers else text("Во ред.")
        if isinstance(a, tuple):
            return self.reply(*a)
        self.reply(200, {"id": "msg_1", "type": "message", "role": "assistant", "model": usluga.Claude.model, "stop_sequence": None,
                         "usage": USAGE, **a})

    def log_message(self, *args):
        pass


class AssistantBase(FireBase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeClaude)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.settings_ = override_settings(GROQ_API_KEY="", ANTHROPIC_API_KEY="sk-ant-test", ASISTENT_BACKGROUND=False, ASISTENT_MESECNO_USD=20.0,
                                          ASISTENT_API_BASE=f"http://127.0.0.1:{cls.server.server_port}")
        cls.settings_.enable()

    @classmethod
    def tearDownClass(cls):
        cls.settings_.disable()
        cls.server.shutdown()
        cls.server.server_close()
        super().tearDownClass()

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.boss = make_user("komandant", roles=[roles.COMMANDER])
        cls.ana = Vraboten.objects.create(ime="Ана", prezime="Јованоска", smena_id=1, sluzben_broj="777123", telefon="070111222")
        cls.petar = Vraboten.objects.create(ime="Петар", prezime="Петров", smena_id=2)
        cls.sick = Otsustvo.objects.create(vraboten=cls.ana, vid="B", od=date(2026, 3, 9), do=date(2026, 3, 13))
        cls.leave = Otsustvo.objects.create(vraboten=cls.petar, vid="GO", od=date(2026, 3, 9), do=date(2026, 3, 13))
        cls.truck = Vozilo.objects.create(ime="Стара 3та")
        for day, hours in ((3, 2), (5, 3.5)):
            left = datetime(2026, 3, day, 8, tzinfo=SK)
            Izlez.objects.create(vozilo=cls.truck, trgna=left, vrati=left + timedelta(hours=hours), vozac="Тајниот Возач")

    def setUp(self):
        FakeClaude.calls, FakeClaude.answers = [], []

    def ask(self, user, question, *answers, **extra):
        FakeClaude.answers = list(answers)
        login_fully(self.client, user)
        return self.client.post(reverse("asistent:prasaj"), {"tekst": question, **extra}, follow=True)

    def results(self, call=-1):
        """The tool results in one request."""
        return FakeClaude.calls[call][2]["messages"][-1]["content"]

    def data(self, call=-1):
        return json.loads(self.results(call)[0]["content"])


class AnswerTests(AssistantBase):
    def test_question_table_answer(self):
        page = self.ask(self.boss, "Колку работеше Стара 3та во март?",
                        use("pregledaj", izvor="casovi_vozila", od="2026-03-01", do="2026-03-31"),
                        text("Возилото работеше **5,5 часа**.\n\n- два излеза"))
        self.assertContains(page, "<strong>5,5 часа</strong>")
        self.assertContains(page, "Работни часови на возилата (од 01.03.2026, до 31.03.2026)")
        data = self.data()
        self.assertEqual(data["redovi"], [["Стара 3та", 2, 5.5, 5.5, 0.0, 0, 0, 0]])
        self.assertEqual(data["vkupno"]["Часови вкупно"], 5.5)
        first, second = FakeClaude.calls[0][2], FakeClaude.calls[1][2]
        self.assertEqual(first["model"], "claude-opus-5-6")
        self.assertEqual(first["fallbacks"], "default")
        self.assertIn("server-side-fallback-2026-07-01", FakeClaude.calls[0][1]["anthropic-beta"])
        self.assertEqual((first["system"], first["tools"]), (second["system"], second["tools"]))
        self.assertEqual(second["messages"][:1], first["messages"])
        self.assertEqual(second["messages"][1]["content"][0], {"type": "thinking", "thinking": "", "signature": "sig"})  # unchanged
        q = Prasanje.objects.get()
        one = Decimal("0.004") + Decimal("0.01") + Decimal("0.002") + Decimal("0.002")
        self.assertEqual((q.status, q.cena_usd), ("gotovo", 2 * one))
        self.assertTrue(AuditEntry.objects.filter(action="view", user=self.boss, object_id=str(q.pk)).exists())

    def test_two_tools_in_one_answer_and_errors_go_back(self):
        both = use("pregledaj", 1, izvor="dezurstvo", datum="2026-03-10")
        both["content"].append({"type": "tool_use", "id": "toolu_2", "name": "pregledaj", "input": {"izvor": "casovi_vozila", "od": "глупост", "do": "x"}})
        both["content"].append({"type": "tool_use", "id": "toolu_3", "name": "izbrisi", "input": {}})
        both["content"].append({"type": "tool_use", "id": "toolu_4", "name": "pregledaj", "input": {"izvor": "dezurstvo", "datum": "2026-03-10", "smena": 1}})
        self.ask(self.boss, "Кој работи?", both, text("Ете."))
        got = self.results()
        self.assertEqual([r["tool_use_id"] for r in got], ["toolu_1", "toolu_2", "toolu_3", "toolu_4"])
        self.assertEqual([r.get("is_error", False) for r in got], [False, True, True, True])
        self.assertIn("не прима: smena", got[3]["content"])

    def test_follow_up_sends_the_conversation_as_text(self):
        self.ask(self.boss, "Прво", use("napravi_excel", naslov="Возила", tabeli=[
            {"ime": "Март", "izvor": "casovi_vozila", "od": "2026-03-01", "do": "2026-03-31"}]), text("Одговор еден"))
        first = Prasanje.objects.get()
        page = self.ask(self.boss, "Додади и април", text("Одговор два"), prvo=first.pk)
        sent = FakeClaude.calls[-1][2]["messages"]
        self.assertEqual([m["role"] for m in sent], ["user", "assistant", "user"])
        self.assertEqual((sent[0]["content"], sent[1]["content"]), ("Прво", "Одговор еден"))
        self.assertIn("2026-03-31", sent[2]["content"])
        self.assertTrue(sent[2]["content"].endswith("Додади и април"))
        self.assertContains(page, "Одговор еден")
        self.assertContains(page, "Одговор два")
        self.assertEqual(Prasanje.objects.latest("pk").prvo, first)

    def test_it_must_answer_at_the_last_step(self):
        steps = [use("pregledaj", n, izvor="dezurstvo", datum="2026-03-10") for n in range(1, razgovor.MAX_STEPS)]
        self.ask(self.boss, "Многу", *steps, text("Крај."))
        self.assertEqual(len(FakeClaude.calls), razgovor.MAX_STEPS)
        self.assertEqual([c[2]["tool_choice"]["type"] for c in FakeClaude.calls][-2:], ["auto", "none"])
        self.assertEqual(Prasanje.objects.get().odgovor, "Крај.")

    def test_every_failure_says_what_to_do_and_the_page_works(self):
        err = lambda kind, msg="x": {"type": "error", "error": {"type": kind, "message": msg}}  # noqa: E731
        for answers, says in (
            ([(401, err("authentication_error"))], "Клучот за асистентот не важи"),
            ([(400, err("invalid_request_error", "Your credit balance is too low"))], "Нема средства"),
            ([(429, err("rate_limit_error"))] * 2, "Премногу прашања"),
            ([(529, err("overloaded_error"))] * 2, "преоптоварена"),
            ([(400, err("invalid_request_error"))], "не можеше да одговори"),
            ([{"content": [], "stop_reason": "refusal"}], "не може да одговори на ова"),
            ([{"content": [{"type": "text", "text": "пола"}], "stop_reason": "max_tokens"}] * 2, "предолг"),
            ([{"content": [], "stop_reason": "end_turn"}], "не даде одговор"),
        ):
            with self.subTest(says), self.assertLogs("asistent", "ERROR") if isinstance(answers[0], tuple) else self.subTest():
                page = self.ask(self.boss, "Прашање", *answers)
                self.assertContains(page, says)
                self.assertEqual(Prasanje.objects.latest("pk").status, "greska")
        with override_settings(ASISTENT_API_BASE="http://127.0.0.1:9"), self.assertLogs("asistent", "ERROR"):
            self.assertContains(self.ask(self.boss, "Прашање"), "Нема врска со асистентот")

    def test_a_broken_table_is_reported_not_guessed(self):
        from unittest import mock

        with mock.patch.object(podatoci.SOURCES["dezurstvo"], "run", side_effect=RuntimeError("тајна")), self.assertLogs("asistent", "ERROR"):
            self.ask(self.boss, "Кој?", use("pregledaj", izvor="dezurstvo", datum="2026-03-10"), text("Не можам."))
        self.assertEqual((self.results()[0]["content"], self.results()[0]["is_error"]), ("Податоците не можеа да се прочитаат.", True))


class PrivacyTests(AssistantBase):
    def everything_sent(self):
        return json.dumps([c[2] for c in FakeClaude.calls], ensure_ascii=False)

    def test_names_become_codes_and_come_back(self):
        code = f"[V{self.ana.pk}]"
        page = self.ask(self.boss, "Колку часа има Ана  Јованоска, а колку Петров? Тел 070 111-222",
                        use("pregledaj", izvor="casovi_vraboteni", godina=2026, mesec=3), text(f"{code} има 100 часа. [V99999999]"))
        sent = self.everything_sent()
        for secret in ("Јованоска", "Ана ", "Петров", "777123", "070 111", "komandant"):
            self.assertNotIn(secret, sent)
        self.assertIn(f"{code}, а колку [V{self.petar.pk}]? Тел [број]", sent)
        self.assertContains(page, "Јованоска Ана има 100 часа. (вработен)")

    def test_sick_leave_is_not_sent_per_person(self):
        self.ask(self.boss, "Часови и отсуства", use("pregledaj", 1, izvor="casovi_vraboteni", godina=2026, mesec=3),
                 use("pregledaj", 2, izvor="otsustva", od="2026-03-01", do="2026-03-31"), text("Ете."))
        hours, absences = self.data(1), self.data(2)
        self.assertNotIn("Боледување", hours["koloni"])
        self.assertIn("Отсуства вкупно", hours["koloni"])
        self.assertNotIn("Годишен одмор", hours["koloni"])  # otherwise the rest is the sick leave
        self.assertEqual([r[0] for r in absences["redovi"]], [f"[V{self.petar.pk}]"])
        self.assertEqual((absences["broj_na_boleduvanja"], absences["broj_redovi"]), (1, 1))
        self.assertIn("Боледувања: 1.", absences["napomeni"][0])
        self.assertNotIn("broj_na_boleduvanja", hours)

    def test_addresses_and_drivers_stay_here(self):
        fire(adresa="Тајна улица 5", opis="Таен опис", rakovodi="Таен Раководител", prijaven=datetime(2026, 3, 4, 8, tzinfo=SK))
        self.ask(self.boss, "Што имаше?", use("pregledaj", 1, izvor="aktivni_pozari", od="2026-03-01", do="2026-03-31"),
                 use("pregledaj", 2, izvor="izlezi_vozila", od="2026-03-01", do="2026-03-31"), text("Ете."))
        self.assertEqual((self.data(1)["broj_redovi"], self.data(2)["broj_redovi"]), (1, 2))
        for secret in ("Тајна улица", "Таен", "Тајниот"):
            self.assertNotIn(secret, self.everything_sent())

    def test_no_statistics_column_with_an_address_is_sent(self):
        for key in BY_KEY:
            sent = [c.label for c in podatoci._report(key).cols if c.access == podatoci.SEND]
            self.assertFalse({"Улица и број", "Локација"} & set(sent), key)

    def test_a_shift_commander_gets_their_own_shift_only(self):
        self.assertIn("[вработен што корисникот не го гледа]", maska.hide("Часови на Петар Петров", self.leader))
        self.assertEqual(maska.show(f"[V{self.petar.pk}]", self.leader), "(вработен)")
        ana, petar = f"V{self.ana.pk}", f"V{self.petar.pk}"
        self.assertEqual(maska.show(f"**{ana}**, {petar}, V99999999, XV{self.ana.pk}, {ana}а", self.leader),
                         f"**Јованоска Ана**, {petar}, V99999999, XV{self.ana.pk}, {ana}а")
        self.ask(self.leader, "Часови", use("pregledaj", 1, izvor="casovi_vraboteni", godina=2026, mesec=3),
                 use("pregledaj", 2, izvor="casovi_vraboteni", godina=2026, mesec=3, smena=2),
                 use("pregledaj", 3, izvor="dezurstvo", datum="2026-03-03"), text("Ете."))
        self.assertEqual([r[1] for r in self.data(1)["redovi"]], [f"[V{self.ana.pk}]"])
        self.assertTrue(self.results(2)[0]["is_error"])
        self.assertNotIn(f"[V{self.petar.pk}]", self.results(3)[0]["content"])

    def test_each_source_needs_its_permission(self):
        for key, source in podatoci.SOURCES.items():
            with self.subTest(key), self.assertRaisesMessage(podatoci.DataError, "нема дозвола"):
                podatoci.table(make_user(f"bez-{key}"), key, {})

    def test_nothing_can_be_changed_while_looking(self):
        from unittest import mock

        with mock.patch.object(podatoci.SOURCES["dezurstvo"], "run", side_effect=lambda u, p: Vozilo.objects.create(ime="Ново")):
            with self.assertRaises(InternalError):
                podatoci.table(self.boss, "dezurstvo", {})
        Vozilo.objects.create(ime="Ново")  # and afterwards the system can


class NumbersTests(AssistantBase):
    """The assistant's tables are the numbers of the pages."""

    def test_same_as_the_pages(self):
        t = podatoci.table(self.boss, "casovi_vraboteni", {"godina": 2026, "mesec": 3, "smena": 1})
        rep = raspored.month_report(2026, 3, 1)
        at = {c.label: i for i, c in enumerate(t.cols)}
        for label, key, _ in podatoci.HOURS:
            if key:
                self.assertEqual(t.totals()[at[label]], rep["totals"][key], label)
        self.assertEqual(t.totals()[at["Отсуства вкупно"]], sum(rep["totals"][k] for k in ("vacation", "sick", "paid")))
        one = podatoci.table(self.boss, "casovi_vraboteni", {"godina": 2026, "mesec": 3, "vraboten": self.petar.pk})
        self.assertEqual([r[2] for r in one.rows], [self.petar])
        t = podatoci.table(self.boss, "casovi_vozila", {"od": "2026-03-01", "do": "2026-03-31", "vozilo": "стара"})
        self.assertEqual(t.rows[0][2], izvestaj.hours(izvestaj.report(date(2026, 3, 1), date(2026, 3, 31))["total"].vreme))

    def test_statistics_and_sheets(self):
        for n, month in ((1, 3), (2, 7)):
            Pozar.objects.create(godina=2026, reden_broj=n, pozar_nastanal=datetime(2026, month, 2, 23, 30, tzinfo=SK))
        Pozar.objects.create(godina=2026, reden_broj=3)
        for key in podatoci.STATISTICS:
            t = podatoci.table(self.boss, "statistika", {"izvestaj": key, "godina": 2026})
            rows, totals = run(BY_KEY[key], 2026)
            self.assertEqual(len(t.rows), len(rows), key)
            json.dumps(podatoci.for_sending(t), default=str)
            if totals and rows:
                self.assertEqual([x for x in t.totals() if x is not None], [x for x in totals if x is not None], key)
        t = podatoci.table(self.boss, "listovi_p1", {"od": "2026-03-01", "do": "2026-03-02"})
        self.assertEqual([r[0] for r in t.rows], ["П-1 1/2026"])
        self.assertIn("Уште 1", t.notes[0])
        self.assertEqual(len(podatoci.table(self.boss, "listovi_p1", {}).rows), 3)
        self.assertEqual(podatoci.table(self.boss, "listovi_p2", {}).rows, [])

    def test_wrong_requests_are_explained(self):
        for key, params in (("нешто", {}), ("statistika", {}), ("statistika", {"izvestaj": "x"}), ("dezurstvo", {}),
                            ("casovi_vozila", {"od": "2026-03-31", "do": "2026-03-01"}), ("casovi_vozila", {"od": "2026-03-31"}),
                            ("casovi_vozila", {"od": "2000-01-01", "do": "2026-03-01"}), ("casovi_vraboteni", {"godina": 2026}),
                            ("casovi_vraboteni", {"godina": 2026, "mesec": 13}), ("listovi_p1", {"opstina": "Нема таква"}),
                            ("casovi_vozila", {"od": "2026-03-01", "do": "2026-03-02", "namena": "x"}), ("dezurstvo", {"datum": "1980-01-01"})):
            with self.subTest((key, params)), self.assertRaises(podatoci.DataError):
                podatoci.table(self.boss, key, params)

    def test_a_long_table_is_cut_but_the_totals_are_not(self):
        t = podatoci.Table([podatoci.Col("Број", total=True)], [[1]] * 400)
        sent = podatoci.for_sending(t)
        self.assertEqual((len(sent["redovi"]), sent["broj_redovi"], sent["vkupno"]), (150, 400, {"Број": 400}))
        self.assertIn("150 од 400", sent["napomeni"][0])


class ExcelTests(AssistantBase):
    def make(self, user, tabs):
        page = self.ask(user, "Excel", use("napravi_excel", naslov=f"Часови [V{self.ana.pk}]", tabeli=tabs), text("Готово."))
        return page, Prasanje.objects.latest("pk")

    def test_pay_hours_of_all_shifts_in_one_file(self):
        page, q = self.make(self.boss, [{"ime": f"Смена {s}", "izvor": "casovi_vraboteni", "godina": 2026, "mesec": 3, "smena": s} for s in (1, 2, 3, 4)])
        self.assertEqual(self.data()["tabeli"][0], {"ime": "Смена 1", "broj_redovi": 1})
        url = reverse("asistent:excel", args=[q.pk, 0])
        self.assertContains(page, url)
        response = self.client.get(url)
        wb = load_workbook(BytesIO(response.content))
        self.assertEqual(wb.sheetnames, ["Смена 1", "Смена 2", "Смена 3", "Смена 4"])
        ws = wb["Смена 1"]
        self.assertEqual(ws["A1"].value, "Часови Јованоска Ана")
        head, row, total = ([c.value for c in ws[n]] for n in (3, 4, 5))
        self.assertEqual(row[head.index("Вработен")], "Јованоска Ана")
        self.assertEqual(row[head.index("Боледување")], 40)  # the file is complete
        self.assertEqual((total[0], total[head.index("Боледување")]), ("Вкупно", 40))
        self.assertTrue(AuditEntry.objects.filter(action="export", user=self.boss, object_id=str(q.pk)).exists())
        self.assertEqual(self.client.get(reverse("asistent:excel", args=[q.pk, 1])).status_code, 404)

    def test_every_table_can_be_a_tab(self):
        fire(adresa="Улица 5", prijaven=datetime(2026, 3, 4, 8, tzinfo=SK))
        given = {"od": "2026-03-01", "do": "2026-03-31", "datum": "2026-03-10", "godina": 2026, "mesec": 3, "izvestaj": "p1-opstina"}
        tabs = [{"ime": s.title, "izvor": k, **{p: v for p, v in given.items() if p in s.params}} for k, s in podatoci.SOURCES.items()]
        _, q = self.make(self.boss, tabs)
        response = self.client.get(reverse("asistent:excel", args=[q.pk, 0]))
        wb = load_workbook(BytesIO(response.content))
        self.assertEqual(len(wb.sheetnames), len(podatoci.SOURCES))
        self.assertIn("Улица 5", [c.value for c in wb["Активни пожари"][4]])

    def test_wrong_files_are_refused(self):
        for tabs in ([], "x", [{"ime": "а", "izvor": "нема"}], [{"ime": "а", "izvor": "dezurstvo"}], [{}], [1],
                     [{"ime": "а", "izvor": "dezurstvo", "datum": "2026-03-10"}] * 25):
            with self.subTest(tabs):
                _, q = self.make(self.boss, tabs)
                self.assertEqual(q.excel, [])
                self.assertTrue(self.results()[0]["is_error"])

    def test_permission_is_checked_again_on_download(self):
        _, q = self.make(self.leader, [{"ime": "а", "izvor": "casovi_vraboteni", "godina": 2026, "mesec": 3, "smena": 1}])
        url = reverse("asistent:excel", args=[q.pk, 0])
        self.assertEqual(self.client.get(url).status_code, 200)
        type(self.leader).objects.filter(pk=self.leader.pk).update(smena_id=2)
        self.assertContains(self.client.get(url, follow=True), "Датотеката не може да се направи")
        login_fully(self.client, self.boss)
        self.assertEqual(self.client.get(url).status_code, 404)  # someone else's


class PageTests(AssistantBase):
    def test_who_may_use_it(self):
        for user, status in ((self.admin, 200), (self.boss, 200), (self.leader, 200), (self.writer, 403), (self.reader, 403)):
            login_fully(self.client, user)
            self.assertEqual(self.client.get(reverse("asistent:pocetok")).status_code, status, user)
            menu = self.client.get(reverse("core:home"))
            (self.assertContains if status == 200 else self.assertNotContains)(menu, reverse("asistent:pocetok"))
        self.assertEqual(self.client.post(reverse("asistent:prasaj"), {"tekst": "а"}).status_code, 403)
        self.client.logout()
        self.assertEqual(self.client.get(reverse("asistent:pocetok")).status_code, 302)

    def test_off_without_a_key(self):
        with override_settings(ANTHROPIC_API_KEY=""):
            page = self.ask(self.boss, "Има ли некој?")
            self.assertContains(page, "не е вклучен")
            self.assertNotContains(self.client.get(reverse("core:home")), reverse("asistent:pocetok"))
            with self.assertRaisesMessage(CommandError, "off"):
                call_command("asistent", "check")
        self.assertEqual((FakeClaude.calls, Prasanje.objects.count()), ([], 0))

    def test_someone_elses_conversation_is_not_found(self):
        self.ask(self.boss, "Мое")
        q = Prasanje.objects.get()
        login_fully(self.client, self.admin)
        for name in ("razgovor", "sostojba"):
            self.assertEqual(self.client.get(reverse(f"asistent:{name}", args=[q.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("asistent:prasaj"), {"tekst": "а", "prvo": q.pk}).status_code, 404)
        self.assertEqual(self.client.post(reverse("asistent:prasaj"), {"tekst": "а", "prvo": "x"}).status_code, 404)
        self.assertNotContains(self.client.get(reverse("asistent:pocetok")), "Мое")

    def test_waiting_page_and_one_question_at_a_time(self):
        q = Prasanje.objects.create(user=self.boss, tekst="Чекам", tekst_praten="Чекам")
        login_fully(self.client, self.boss)
        url = reverse("asistent:sostojba", args=[q.pk])
        self.assertContains(self.client.get(reverse("asistent:razgovor", args=[q.pk])), f'data-ceka="{url}"')
        self.assertEqual(self.client.get(url).json(), {"ceka": True})
        self.assertContains(self.ask(self.boss, "Уште едно"), "сè уште се подготвува")
        Prasanje.objects.filter(pk=q.pk).update(created_at=timezone.now() - timedelta(minutes=10))
        self.assertEqual(self.client.get(url).json(), {"ceka": False})
        self.assertContains(self.client.get(reverse("asistent:razgovor", args=[q.pk])), "Одговорот не стигна")
        self.assertContains(self.ask(self.boss, "Уште едно"), "Во ред.")

    def test_empty_long_and_over_the_limit(self):
        self.assertContains(self.ask(self.boss, "   "), "Напишете прашање")
        self.assertContains(self.ask(self.boss, "а" * 2001), "подолго")
        Prasanje.objects.create(user=self.admin, tekst="а", status="gotovo", cena_usd=20)
        self.assertContains(self.ask(self.boss, "Може?"), "Месечниот лимит")
        self.assertEqual(FakeClaude.calls, [])
        Prasanje.objects.update(created_at=timezone.now() - timedelta(days=40))
        self.assertContains(self.ask(self.boss, "Може?"), "Во ред.")

    def test_old_conversations_go_unless_still_used(self):
        old = timezone.now() - timedelta(days=100)
        a, b, c = (Prasanje.objects.create(user=self.boss, tekst=t, tekst_praten=t, odgovor="о", status="gotovo") for t in "абв")
        Prasanje.objects.update(created_at=old)
        follow = Prasanje.objects.create(user=self.boss, tekst="г", tekst_praten="г", odgovor="о", status="gotovo", prvo=b)
        self.ask(self.boss, "Продолжи", prvo=c.pk)
        self.assertEqual(set(Prasanje.objects.exclude(tekst="Продолжи")), {b, c, follow})

    def test_pop_up_on_the_other_pages(self):
        for user, there in ((self.boss, True), (self.reader, False)):
            login_fully(self.client, user)
            home = self.client.get(reverse("core:home"))
            (self.assertContains if there else self.assertNotContains)(home, "data-pop-open")
        login_fully(self.client, self.boss)
        self.assertNotContains(self.client.get(reverse("asistent:pocetok")), "data-pop-open")  # the page itself is enough
        type(self.boss).objects.filter(pk=self.boss.pk).update(must_change_password=True)
        self.assertNotContains(self.client.get(reverse("core:home"), follow=True), "data-pop-open")  # nothing works before that
        type(self.boss).objects.filter(pk=self.boss.pk).update(must_change_password=False)
        with override_settings(ANTHROPIC_API_KEY=""):
            self.assertNotContains(self.client.get(reverse("core:home")), "data-pop-open")

    def test_pop_up_gets_only_the_content(self):
        login_fully(self.client, self.boss)
        pop = {"HTTP_X_PROZOREC": "1"}
        start = self.client.get(reverse("asistent:pocetok"), **pop)
        self.assertEqual(start["X-Prozorec"], "1")
        self.assertNotContains(start, "<html")
        FakeClaude.answers = [text("Одговор во прозорец")]
        page = self.client.post(reverse("asistent:prasaj"), {"tekst": "Прашање"}, follow=True, **pop)
        q = Prasanje.objects.get()
        self.assertContains(page, "Одговор во прозорец")
        self.assertContains(page, f'data-razgovor="{q.pk}"')
        self.assertNotContains(page, "<html")
        wrong = self.client.post(reverse("asistent:prasaj"), {"tekst": " ", "prvo": q.pk}, follow=True, **pop)
        self.assertContains(wrong, "data-greska")
        self.assertContains(wrong, "Напишете прашање")
        self.client.logout()
        self.assertNotIn("X-Prozorec", self.client.get(reverse("asistent:pocetok"), follow=True, **pop))

    def test_check_command(self):
        out = StringIO()
        call_command("asistent", "check", stdout=out)
        self.assertIn("the key works", out.getvalue())
        FakeClaude.answers = [(401, {"type": "error", "error": {"type": "authentication_error", "message": "x"}})]
        with self.assertRaisesMessage(CommandError, "does not accept"):
            call_command("asistent", "check")


def groq(content="", *calls, finish=None, **extra):
    """One answer in Groq's format. calls: (name, arguments as a dict or as raw text)."""
    message = {"role": "assistant", "content": content, **extra}
    if calls:
        message["tool_calls"] = [{"id": f"call_{n}", "type": "function", "function": {
            "name": name, "arguments": given if isinstance(given, str) else json.dumps(given)}} for n, (name, given) in enumerate(calls, 1)]
    return 200, {"choices": [{"message": message, "finish_reason": finish or ("tool_calls" if calls else "stop")}], "usage": {}}


def groq_error(status, message="x", code="", **headers):
    return status, {"error": {"message": message, "code": code}}, headers


DAY = groq_error(429, "Rate limit reached on tokens per day (TPD): Limit 200000", **{"retry-after": "20"})


class GroqTests(AssistantBase):
    """The free service: other format, small limits. What may be sent is the same code as for Claude."""

    def setUp(self):
        super().setUp()
        on = override_settings(GROQ_API_KEY="gsk_test", ANTHROPIC_API_KEY="")
        on.enable()
        self.addCleanup(on.disable)
        self.naps = []
        from unittest import mock

        nap = mock.patch.object(usluga.time, "sleep", self.naps.append)
        nap.start()
        self.addCleanup(nap.stop)

    def test_question_table_answer(self):
        page = self.ask(self.boss, "Часови на Ана Јованоска?", groq("", ("pregledaj", {"izvor": "casovi_vraboteni", "godina": 2026, "mesec": 3}),
                                                                     reasoning="мисла"), groq(f"[V{self.ana.pk}]: **100** часа"))
        self.assertContains(page, "Јованоска Ана: <strong>100</strong> часа")
        self.assertContains(page, "Groq (САД)")
        self.assertNotContains(page, "Claude")
        path, headers, first = FakeClaude.calls[0]
        second = FakeClaude.calls[1][2]
        self.assertEqual((path, headers["Authorization"], first["model"]), ("/openai/v1/chat/completions", "Bearer gsk_test", "openai/gpt-oss-120b"))
        self.assertEqual([m["role"] for m in second["messages"]], ["system", "user", "assistant", "tool"])
        self.assertEqual((second["messages"][2]["reasoning"], second["messages"][3]["tool_call_id"]), ("мисла", "call_1"))
        self.assertEqual(json.loads(second["messages"][3]["content"])["broj_redovi"], 2)
        for secret in ("Јованоска", "Петров", "777123", "Боледување\""):
            self.assertNotIn(secret, json.dumps([c[2] for c in FakeClaude.calls], ensure_ascii=False))
        self.assertEqual(Prasanje.objects.get().cena_usd, 0)

    def test_wrong_calls_go_back_and_the_last_step_answers(self):
        self.ask(self.boss, "Кој?", groq("", ("pregledaj", "не е JSON"), ("pregledaj", "[1]"), ("izbrisi", {}), ("upatstvo", {"del": "99"})), groq("Ете."))
        self.assertEqual([m["content"][:6] for m in FakeClaude.calls[1][2]["messages"][-4:]], ["ERROR:"] * 4)
        FakeClaude.calls.clear()
        self.ask(self.boss, "Многу", *[groq("", ("pregledaj", {"izvor": "dezurstvo", "datum": "2026-03-10"}))] * (razgovor.MAX_STEPS - 1), groq("Крај."))
        self.assertEqual([c[2]["tool_choice"] for c in FakeClaude.calls][-2:], ["auto", "none"])
        self.assertEqual(Prasanje.objects.latest("pk").odgovor, "Крај.")

    def test_a_full_minute_is_waited_out(self):
        self.assertContains(self.ask(self.boss, "Може?", groq_error(429, "tokens per minute (TPM)", **{"retry-after": "12"}),
                                     groq_error(400, code="tool_use_failed"), groq_error(503), groq("Може.")), "Може.")
        self.assertEqual(self.naps, [12.5, 1, 1])
        self.assertIn("your tool call was refused: x", FakeClaude.calls[-1][2]["messages"][-1]["content"])

    def test_groq_does_not_check_the_parameters_we_do(self):
        self.ask(self.boss, "Кој?", groq("", ("pregledaj", {}), ("pregledaj", {"izvor": "statistika", "izvestaj": "x"}),
                                         ("napravi_excel", {"naslov": "а"}), ("napravi_excel", {"naslov": "а", "tabeli": [{"ime": "а"}]})), groq("Ете."))
        self.assertEqual([m["content"][:6] for m in FakeClaude.calls[1][2]["messages"][-4:]], ["ERROR:"] * 4)
        sent = json.dumps(FakeClaude.calls[0][2]["tools"], ensure_ascii=False)
        for word in ('"enum"', '"required"', "additionalProperties"):
            self.assertNotIn(word, sent)
        self.assertIn("One of: listovi_p1, ", sent)

    def test_too_much_for_a_whole_minute_is_trimmed_not_waited_for(self):
        big = groq_error(429, "tokens per minute (TPM): Limit 8000, Used 0, Requested 9100. Please", **{"retry-after": "5"})
        look = groq("", ("pregledaj", {"izvor": "dezurstvo", "datum": "2026-03-10"}))
        self.assertContains(self.ask(self.boss, "Може?", look, look, big, groq("Може.")), "Може.")
        first, second = [json.loads(m["content"]) for m in FakeClaude.calls[-1][2]["messages"] if m["role"] == "tool"]
        self.assertEqual(("redovi" in first, "broj_redovi" in first, "redovi" in second, self.naps), (False, True, True, []))
        think = groq("", ("pregledaj", {"izvor": "dezurstvo", "datum": "2026-03-10"}), reasoning="долга мисла")
        self.assertContains(self.ask(self.boss, "Може?", think, big, big, groq("Може.")), "Може.")
        self.assertNotIn("reasoning", FakeClaude.calls[-1][2]["messages"][2])
        with self.assertLogs("asistent", "ERROR"):
            self.assertContains(self.ask(self.boss, "Може?", big), "премногу податоци")

    def test_every_failure_says_what_to_do(self):
        for answers, says in (
            ([groq_error(401)], "Клучот за асистентот не важи"),
            ([groq_error(403, code="model_permission_blocked_org")] * 2, "Моделот не е дозволен"),
            ([DAY, DAY], "дневен лимит"),
            ([DAY, groq_error(403, code="model_permission_blocked_org")], "дневен лимит"),  # the first reason counts
            ([groq_error(429, "tokens per minute", **{"retry-after": "400"})], "Премногу прашања"),
            ([groq_error(413, "Request too large")], "премногу податоци"),
            ([groq_error(503)] * 3, "преоптоварена"),
            ([groq_error(400, code="tool_use_failed")] * 3, "не можеше да одговори"),
            ([(200, {"чудно": 1})], "не можеше да одговори"),
        ):
            with self.subTest(says), self.assertLogs("asistent", "ERROR"):
                self.assertContains(self.ask(self.boss, "Прашање", *answers), says)
        self.assertContains(self.ask(self.boss, "Прашање", *[groq("пола", finish="length")] * 2), "предолг")
        self.assertContains(self.ask(self.boss, "Прашање", groq("пола", finish="length"), groq("Кратко.")), "Кратко.")
        self.assertIn("at most 60 words", FakeClaude.calls[-1][2]["messages"][-1]["content"])
        look = groq("", ("pregledaj", {"izvor": "dezurstvo", "datum": "2026-03-10"}))
        self.ask(self.boss, "Прашање", look, look, groq("пола", finish="length"), groq("Кратко."))
        self.assertNotIn('"redovi": [', json.dumps(FakeClaude.calls[-1][2]["messages"]).replace('\\"', '"'))
        self.assertContains(self.ask(self.boss, "Прашање", groq(" ")), "не даде одговор")
        with override_settings(ASISTENT_API_BASE="http://127.0.0.1:9"), self.assertLogs("asistent", "ERROR"):
            self.assertContains(self.ask(self.boss, "Прашање"), "Нема врска со асистентот")

    def test_backup_model_when_the_day_is_used_up(self):
        look = groq("", ("pregledaj", {"izvor": "dezurstvo", "datum": "2026-03-10"}))
        with self.assertLogs("asistent", "WARNING"):
            page = self.ask(self.boss, "Може?", look, DAY, look, groq("Може."))
        self.assertContains(page, "Може.")
        self.assertContains(page, "Одговори резервната услуга: Groq (САД), openai/gpt-oss-20b")
        self.assertEqual([c[2]["model"][-4:] for c in FakeClaude.calls], ["120b", "120b", "-20b", "-20b"])
        self.assertEqual([len(c[2]["messages"]) for c in FakeClaude.calls], [2, 4, 2, 4])  # it starts again, nothing left over
        self.assertEqual((len(Prasanje.objects.get().izvori), self.naps), (2, []))

    def test_no_backup_note_when_nobody_answered(self):
        with self.assertLogs("asistent", "ERROR"):
            self.assertNotContains(self.ask(self.boss, "Може?", DAY, DAY), "резервната")

    def test_claude_is_the_last_and_only_within_its_dollars(self):
        with override_settings(ANTHROPIC_API_KEY="sk-ant-test"):
            with self.assertLogs("asistent", "WARNING"):
                page = self.ask(self.boss, "Може?", DAY, DAY, text("Од Claude."))
            self.assertContains(page, "Од Claude.")
            self.assertContains(page, "до Groq (САД) или Claude (Anthropic, САД).")
            self.assertTrue(FakeClaude.calls[-1][0].startswith("/v1/messages"))
            self.assertGreater(Prasanje.objects.get().cena_usd, 0)
            FakeClaude.calls.clear()
            self.ask(self.boss, "Може?", groq("Од Groq."))  # the free one first
            self.assertEqual(len(FakeClaude.calls), 1)
            Prasanje.objects.create(user=self.admin, tekst="а", status="gotovo", cena_usd=50)
            FakeClaude.calls.clear()
            with self.assertLogs("asistent", "WARNING"):
                self.assertContains(self.ask(self.boss, "Може?", DAY, DAY, text("Не.")), "дневен лимит")
            self.assertEqual(len(FakeClaude.calls), 2)  # Claude was not asked

    def test_slips_of_the_small_model_are_understood(self):
        self.ask(self.boss, "Часови?",
                 groq("", ("pregledaj", {"izvor": "casovi_vrabотени", "godина": 2026, "mesец": 3, "vraboten": f"[V{self.ana.pk}]", "grupiraj_po": "smena"}),
                      ("napravi_excel", {"naslov": "а", "tabeli": [{"ime": "а", "izvor": "casovi_vrabотени", "godina": 2026, "mesец": 3}]}),
                      ("pregledaj", {"izvor": "casovi_vraboteni", "godina": 2026, "mesec": 3, "nesto": 1}),
                      ("pregledaj", {"izvor": "casovi_vraboteni", "godina": 2026, "mesec": 3, "vraboten": "Ана"})), groq("Ете."))
        out = [m["content"] for m in FakeClaude.calls[1][2]["messages"][-4:]]
        self.assertEqual([o.startswith("ERROR") for o in out], [False, False, True, True], out)
        self.assertEqual(json.loads(out[0])["broj_redovi"], 1)
        saved = Prasanje.objects.get().excel[0]["tabeli"][0]
        self.assertEqual((saved["izvor"], saved["parametri"]), ("casovi_vraboteni", {"godina": 2026, "mesec": 3}))
        for option in podatoci.SOURCES:
            self.assertEqual(podatoci.latin(option), option)

    def test_numbers_without_looking_are_not_shown(self):
        look = groq("", ("pregledaj", {"izvor": "dezurstvo", "datum": "2026-03-10"}))
        page = self.ask(self.boss, "Колку километри?", groq("Поминати се 1.530 км."), look, groq("Поминати се 232 км."))
        self.assertContains(page, "232 км")
        self.assertNotContains(page, "1.530")
        self.assertEqual([c[2]["tool_choice"] for c in FakeClaude.calls], ["auto", "required", "auto"])
        page = self.ask(self.boss, "Колку километри?", groq("Поминати се 1.530 км."), groq("Точно 1.530 км."))
        self.assertContains(page, "без да ги погледне податоците")
        self.assertNotContains(page, "1.530")
        wrong = groq("", ("pregledaj", {"izvor": "нема"}))  # a refused look is not a look
        self.assertContains(self.ask(self.boss, "Колку?", wrong, groq("5 км"), groq("5 км")), "без да ги погледне податоците")
        for fine in ("Не можам да го избришам П-1 број 3.", "1. Отворете Возила.\n2. Изберете возило.", "Во 2026 не знам." if date.today().year == 2026 else "Не."):
            self.assertContains(self.ask(self.boss, "Избриши го листот број 3", groq(fine)), "asistent")
            self.assertEqual(Prasanje.objects.latest("pk").odgovor, fine)

    def test_other_failures_do_not_go_to_the_next(self):
        with override_settings(ANTHROPIC_API_KEY="sk-ant-test"), self.assertLogs("asistent", "ERROR"):
            self.assertContains(self.ask(self.boss, "Може?", groq_error(401)), "Клучот за асистентот не важи")
        self.assertEqual(len(FakeClaude.calls), 1)

    def test_check_names_the_backups(self):
        blocked = groq_error(403, code="model_permission_blocked_org")
        for answers, says in (([DAY, groq("1")], "today's free limit is used up"), ([groq("1"), blocked], "There is no working backup")):
            out, FakeClaude.answers = StringIO(), list(answers)
            call_command("asistent", "check", stdout=out)
            self.assertIn(says, out.getvalue())
        self.assertIn("openai/gpt-oss-20b is switched off", out.getvalue())

    def test_free_so_the_dollar_limit_does_not_apply(self):
        Prasanje.objects.create(user=self.admin, tekst="а", status="gotovo", cena_usd=50)
        self.assertContains(self.ask(self.boss, "Може?", groq("Може.")), "Може.")
        self.assertNotContains(self.client.get(reverse("asistent:pocetok")), "Потрошено")

    def test_check_command(self):
        out = StringIO()
        FakeClaude.answers = [groq("1"), groq("1")]
        call_command("asistent", "check", stdout=out)
        self.assertIn("First: Groq, openai/gpt-oss-120b: the key works", out.getvalue())
        self.assertNotIn("$", out.getvalue())
        for answer, says in ((groq_error(401), "does not accept"), (groq_error(403, code="model_permission_blocked_org"), "switched off")):
            FakeClaude.answers = [answer]
            with self.assertRaisesMessage(CommandError, says):
                call_command("asistent", "check")


class TableTests(AssistantBase):
    def test_a_long_table_is_cut_by_size_and_can_be_sorted(self):
        cols = [podatoci.Col("Име"), podatoci.Col("Часови", total=True), podatoci.Col("Тајно", podatoci.HERE)]
        t = podatoci.Table(cols, [[f"ред {i}", i, -i] for i in range(100)] + [["празно", None, 0]])
        t.sort("часови")
        sent = podatoci.for_sending(t, 400)
        self.assertEqual(sent["redovi"][0], ["ред 99", 99])
        self.assertLess(len(json.dumps(sent["redovi"], ensure_ascii=False)), 500)
        self.assertEqual((sent["broj_redovi"], sent["vkupno"]), (101, {"Часови": 4950}))
        self.assertEqual(sent["najgolemo"], {"Часови": {"vrednost": 99, "redovi_so_taa_vrednost": 1}})  # over all rows, sent or not
        self.assertEqual(sent["najmalo"]["Часови"]["vrednost"], 0)
        self.assertNotIn("najgolemo", podatoci.for_sending(t))  # everything is sent: nothing to add
        t.sort("Часови", smallest_first=True)
        self.assertEqual((t.rows[0][1], t.rows[-1][1]), (0, None))
        with self.assertRaises(podatoci.DataError):
            t.sort("Тајно")  # the order would give it away

    def test_every_sent_column_can_be_sorted(self):
        Pozar.objects.create(godina=2026, reden_broj=1, pozar_nastanal=datetime(2026, 3, 2, tzinfo=SK))
        Pozar.objects.create(godina=2026, reden_broj=2)
        given = {"od": "2026-03-01", "do": "2026-03-31", "datum": "2026-03-10", "godina": 2026, "mesec": 3, "izvestaj": "p1-opstina"}
        for key, source in podatoci.SOURCES.items():
            t = podatoci.table(self.boss, key, {p: v for p, v in given.items() if p in source.params})
            for c in t.cols:
                if c.access == podatoci.SEND:
                    t.sort(c.label)

    def test_sums_by_column(self):
        for n, month in ((1, 3), (2, 3), (3, 7)):
            Pozar.objects.create(godina=2026, reden_broj=n, pozar_nastanal=datetime(2026, month, 1, 0, 30, tzinfo=SK), materijalna_steta_den=n)
        t = podatoci.table(self.boss, "listovi_p1", {}).group("настанал")
        self.assertEqual([r[:3] for r in t.rows], [["03.2026", 2, 3], ["07.2026", 1, 3]])
        t = podatoci.table(self.boss, "casovi_vraboteni", {"godina": 2026, "mesec": 3})
        shifts, all_ = t.group("Смена"), t.totals()
        self.assertEqual([r[1] for r in shifts.rows], [1, 1])
        self.assertEqual(shifts.totals()[2], all_[4])
        self.assertNotIn("Боледување", [c.label for c in shifts.cols])
        t = podatoci.table(self.boss, "otsustva", {"od": "2026-03-01", "do": "2026-03-31"}).group("Вид")
        self.assertEqual([r[0] for r in t.rows], ["Годишен одмор (ГО)"])  # sick leave is not among them
        hours = podatoci.table(self.boss, "casovi_vraboteni", {"godina": 2026, "mesec": 3})
        self.assertIs(hours.group("vraboten"), hours)  # one row per person already
        for hidden in ("Боледување", "Работно место"):
            with self.assertRaises(podatoci.DataError):
                podatoci.table(self.boss, "casovi_vraboteni", {"godina": 2026, "mesec": 3}).group(hidden)

    def test_days_of_the_week_are_given_not_worked_out(self):
        now = timezone.make_aware(datetime(2026, 12, 23, 9), SK)
        from unittest import mock

        with mock.patch.object(razgovor.timezone, "localtime", return_value=now):
            about = razgovor.about_user(self.boss)
        self.assertIn("Саб 2026-12-26", about)
        self.assertIn("Coming days: Чет 2026-12-24", about)
        self.assertIn("the latest first: Вто 2026-12-22", about)
        self.assertIn("Сре 2026-12-16", about)
        duty = podatoci.for_sending(podatoci.table(self.boss, "dezurstvo", {"datum": "2026-12-26"}))
        self.assertTrue(duty["napomeni"][0].startswith("Саб 26.12.2026: дневна Смена"))

    def test_days_in_words(self):
        from unittest import mock

        with mock.patch.object(podatoci.timezone, "localdate", return_value=date(2026, 12, 23)):  # a Wednesday
            for words, day in (("сабота", "2026-12-26"), ("Сабота навечер", "2026-12-26"), ("саботата", "2026-12-26"), ("среда", "2026-12-23"),
                               ("четврток", "2026-12-24"), ("петок", "2026-12-25"), ("минатата сабота", "2026-12-19"), ("минатата среда", "2026-12-16"),
                               ("недела", "2026-12-27"), ("вторник", "2026-12-29"), ("минатиот вторник", "2026-12-22"), ("утре", "2026-12-24"),
                               ("вчера", "2026-12-22"), ("2026-03-10", "2026-03-10"), ("сабота или недела", "сабота или недела")):
                self.assertEqual(podatoci.clean({"datum": words})["datum"], day, words)

    def test_guide_by_section(self):
        self.ask(self.boss, "Како се внесува отсуство?", use("upatstvo", **{"del": "4"}), text("Вака."))
        self.assertIn("тсуств", self.results()[0]["content"])
        titles = [title for title, _ in razgovor.guide().values()]
        self.assertTrue(set(razgovor.TOPICS) <= set(titles), titles)
        self.assertNotIn("Асистент", titles)  # it answered from there instead of from the right section
        self.assertEqual(Prasanje.objects.get().izvori, ["Упатство: Распоред на смени"])


class AnswerHtmlTests(SimpleTestCase):
    def test_everything_but_the_known_marks_is_text(self):
        html = odgovor("<script>alert(1)</script> **<b>а</b>**\n| Смена | Часови |\n|---|---:|\n| <i>1</i> | 1.200,5 |\n| 2 |\n\n1. прво\n2. второ\n- трето")
        self.assertNotIn("<script", html)
        self.assertIn("<strong>&lt;b&gt;а&lt;/b&gt;</strong>", html)
        self.assertIn('<td class="num">1.200,5</td>', html)
        self.assertIn("&lt;i&gt;1&lt;/i&gt;", html)
        self.assertIn('<ol class="answer-ol"><li>прво</li><li>второ</li><li>трето</li></ol>', html)
        self.assertNotIn("<script", odgovor('**<script src="x">** [а](javascript:1) |\n|-|'))
