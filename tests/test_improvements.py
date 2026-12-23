from datetime import datetime
from decimal import Decimal
from io import BytesIO
from zoneinfo import ZoneInfo

from django.test import TestCase
from django.utils import timezone
from openpyxl import load_workbook

from accounts import roles
from audit.models import AuditEntry
from codebooks.importer import compare_or_import
from p1.models import Pozar
from p2.models import Pozar2, Steta

from .helpers import login_fully, make_user

TZ = ZoneInfo("Europe/Skopje")


def dt(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M").replace(tzinfo=TZ)


def complete_p1(**kw):
    data = dict(godina=2026, reden_broj=1, opstina_id=8, gradezen_objekt_id=1, pricina_id=3,
                pozar_nastanal=dt("2026-05-01 09:50"), prijava_primena=dt("2026-05-01 10:00"),
                dojdeno_na_mesto=dt("2026-05-01 10:08"))
    data.update(kw)
    s = Pozar.objects.create(**data)
    s.create_participant_rows()
    return s


def complete_p2(**kw):
    data = dict(godina=2026, reden_broj=1, opstina_id=8, tip_pozar_id=2, nebreznost_id=5,
                vreme_nastanuvanje=dt("2026-08-14 13:10"), vreme_prijavuvanje=dt("2026-08-14 13:25"),
                vreme_pristignuvanje=dt("2026-08-14 13:47"), vreme_likvidiranje=dt("2026-08-14 19:10"))
    data.update(kw)
    s = Pozar2.objects.create(**data)
    s.create_grid_rows()
    Steta.objects.filter(pozar2=s, kategorija_id=1).update(drzavni_ha=Decimal("12.5"), zaguba_000den=850)
    return s


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        compare_or_import(apply=True)
        cls.vnes = make_user("vnes", roles=[roles.DATA_ENTRY])
        cls.citac = make_user("citac", roles=[roles.READ_ONLY])


class CompletenessTests(Base):
    def test_p1_complete_and_missing(self):
        full = complete_p1()
        self.assertEqual(full.missing_for_stats(), [])
        empty = Pozar.objects.create(godina=2026, reden_broj=2)
        self.assertEqual(len(empty.missing_for_stats()), 6)
        partial = complete_p1(reden_broj=3, gradezen_objekt_id=None, soobrakjajno_sredstvo_id=8)
        self.assertEqual(partial.missing_for_stats(), [])  # a vehicle instead of a building is enough
        self.assertEqual(set(Pozar.objects.filter(Pozar.incomplete_q())), {empty})

    def test_p2_complete_and_missing(self):
        full = complete_p2()
        self.assertEqual(full.missing_for_stats(), [])
        no_area = complete_p2(reden_broj=2)
        Steta.objects.filter(pozar2=no_area).update(drzavni_ha=None)
        labels = [m[0] for m in no_area.missing_for_stats()]
        self.assertEqual(labels, ["Опожарена површина (9.3)"])
        by_intent = complete_p2(reden_broj=3, nebreznost_id=None, namera_id=1)
        self.assertEqual(by_intent.missing_for_stats(), [])
        from p2.views import _steta_totals

        self.assertEqual(set(_steta_totals(Pozar2.objects.all()).filter(Pozar2.incomplete_q())), {no_area})

    def test_list_filter_and_column(self):
        complete_p1()
        Pozar.objects.create(godina=2026, reden_broj=2)
        login_fully(self.client, self.citac)
        page = self.client.get("/p1/?nepotpolni=1")
        self.assertEqual([s.reden_broj for s in page.context["page"]], [2])
        self.assertContains(page, "Недостасува: општина; објект, возило или друго; и уште 4")
        self.assertContains(page, "Нема скен")
        page = self.client.get("/p1/?broj=1")  # everything entered, only the scan is missing
        self.assertNotContains(page, "Недостасува:")
        self.assertContains(page, "Нема скен")

    def test_sheet_page_lists_what_is_missing(self):
        s = Pozar.objects.create(godina=2026, reden_broj=2)
        login_fully(self.client, self.citac)
        page = self.client.get(f"/p1/{s.pk}/")
        self.assertContains(page, "За статистиката недостасува")
        self.assertContains(page, 'data-goto-tab="t3"')
        p2 = complete_p2()
        self.assertNotContains(self.client.get(f"/p2/{p2.pk}/"), "За статистиката недостасува")


class SignatureTests(Base):
    def test_new_sheet_prefills_signatures_from_last_sheet(self):
        complete_p1(komandir_na_ceta="Петар Петровски", komandant="Марко Марковски", created_by=self.vnes)
        complete_p2(komandir_na_ceta="Ана Анева", komandant="Марко Марковски", created_by=self.vnes)
        login_fully(self.client, self.vnes)
        f1 = self.client.get("/p1/nov/").context["form"]
        self.assertEqual((f1["komandir_na_ceta"].value(), f1["komandant"].value()), ("Петар Петровски", "Марко Марковски"))
        f2 = self.client.get("/p2/nov/").context["form"]
        self.assertEqual(f2["komandir_na_ceta"].value(), "Ана Анева")

    def test_no_previous_sheet_no_prefill(self):
        login_fully(self.client, self.vnes)
        self.assertIn(self.client.get("/p1/nov/").context["form"]["komandant"].value(), ("", None))


class ExcelTests(Base):
    def wb(self, url):
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        return load_workbook(BytesIO(r.content))

    def test_p1_full_excel(self):
        a = complete_p1(komandant="Марко")
        a.teskotii.add(5)
        a.ucesnici.filter(tip_ucesnik_id=1).update(broj_ucesnici=6)
        complete_p1(reden_broj=2, godina=2025)
        login_fully(self.client, self.citac)
        wb = self.wb("/p1/excel/?godina=2026")
        self.assertEqual(wb.sheetnames, ["Лист П-1", "11 Учесници", "10.VII Тешкотии", "Документи"])
        rows = list(wb["Лист П-1"].iter_rows(min_row=4, values_only=True))
        self.assertEqual(len(rows), 1)  # the year filter of the list applies
        head = [c.value for c in wb["Лист П-1"][3]]
        self.assertEqual(rows[0][head.index("Општина")], "Центар")
        self.assertEqual(rows[0][head.index("Командант")], "Марко")
        self.assertEqual(len(list(wb["11 Учесници"].iter_rows(min_row=4))), 7)
        self.assertEqual(list(wb["10.VII Тешкотии"].iter_rows(min_row=4, values_only=True))[0][2:], (5, "Недоволно вода"))
        self.assertTrue(AuditEntry.objects.filter(action="export", changes__excel="p1").exists())

    def test_p2_full_excel_has_every_paper_table(self):
        complete_p2()
        login_fully(self.client, self.citac)
        wb = self.wb("/p2/excel/")
        self.assertEqual(len(wb.sheetnames), 8)  # sheet + 6 tables + documents
        main = list(wb["Лист П-2"].iter_rows(min_row=3, values_only=True))
        head = main[0]
        self.assertEqual(main[1][head.index("Опожарено вкупно (ha)")], 12.5)
        counts = [len(list(wb[n].iter_rows(min_row=4))) for n in wb.sheetnames[1:7]]
        self.assertEqual(counts, [8, 7, 4, 8, 4, 8])

    def test_no_role_no_excel(self):
        login_fully(self.client, make_user("nikoj"))
        self.assertEqual(self.client.get("/p1/excel/").status_code, 403)


class MultiPdfTests(Base):
    def test_pdf_of_filtered_sheets(self):
        complete_p1()
        complete_p1(reden_broj=2)
        login_fully(self.client, self.citac)
        r = self.client.get("/p1/pdf/?godina=2026")
        self.assertEqual(r["Content-Type"], "application/pdf")
        self.assertTrue(r.content.startswith(b"%PDF-"))
        complete_p2()
        r2 = self.client.get("/p2/pdf/")
        self.assertTrue(r2.content.startswith(b"%PDF-"))

    def test_too_many_or_none(self):
        login_fully(self.client, self.citac)
        r = self.client.get("/p1/pdf/?godina=2026", follow=True)
        self.assertContains(r, "Нема листови за печатење")
        for n in range(1, 52):
            Pozar.objects.create(godina=2026, reden_broj=n)
        r = self.client.get("/p1/pdf/?godina=2026", follow=True)
        self.assertContains(r, "Избрани се 51 листа")


class HomeSummaryTests(Base):
    def test_counts(self):
        year = timezone.localdate().year
        complete_p1(godina=year)
        Pozar.objects.create(godina=year, reden_broj=2)
        login_fully(self.client, self.citac)
        s = {x["app"]: x for x in self.client.get("/").context["summaries"]}
        self.assertEqual((s["p1"]["count"], s["p1"]["incomplete"], s["p1"]["without_doc"]), (2, 1, 2))
        self.assertEqual(s["p2"]["count"], 0)

    def test_no_role_no_summary(self):
        login_fully(self.client, make_user("nikoj"))
        self.assertEqual(self.client.get("/").context["summaries"], [])


class ExcelTextStaysTextTests(TestCase):
    def test_text_starting_with_equals_is_not_a_formula(self):
        from io import BytesIO

        from openpyxl import load_workbook

        from core.excel import workbook_response

        response = workbook_response([("Т", ["Забелешка"], [['=HYPERLINK("http://example.com","клик")'], ["== важно =="]])], "t.xlsx")
        ws = load_workbook(BytesIO(response.content)).active
        self.assertEqual([c.data_type for c in ws["A"][1:]], ["s", "s"])
        self.assertEqual(ws["A2"].value, '=HYPERLINK("http://example.com","клик")')
