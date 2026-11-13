from decimal import Decimal
from io import BytesIO

from django.test import TestCase

from accounts import roles
from audit.models import AuditEntry
from codebooks.importer import compare_or_import
from dokumenti.models import Dokument
from p1.access_import import import_p1
from p1.models import Pozar
from p2.access_import import import_p2
from statistika.reports import BY_KEY, REPORTS
from statistika.views import run

from .helpers import login_fully, make_user
from .test_p1 import DEMO, HAS_MDBTOOLS


def table(key, year=None):
    rows, _ = run(BY_KEY[key], year)
    return rows


class StatistikaTests(TestCase):
    """Checklist items 12 and 13 of the Access package, on the DEMO data."""

    @classmethod
    def setUpTestData(cls):
        compare_or_import(apply=True)
        if HAS_MDBTOOLS:
            import_p1(DEMO, log=lambda *a: None)
            import_p2(DEMO, log=lambda *a: None)
        cls.reader = make_user("citac", roles=[roles.READ_ONLY])

    def setUp(self):
        if not HAS_MDBTOOLS:
            self.skipTest("mdbtools not installed")

    def test_19_reports_all_run(self):
        self.assertEqual(len(REPORTS), 19)
        for r in REPORTS:
            for year in (None, 2026, 2025):
                rows, totals = run(r, year)
                for row in rows:
                    self.assertEqual(len(row), len(r.columns), r.key)

    def test_p2_pregled(self):
        rows = {r[2]: r for r in table("p2-pregled")}
        # reden broj -> (ha, zaguba, odziv min, trajanje h)
        expected = {1: (Decimal("15.5"), 850, 22, Decimal("6.0")), 2: (Decimal("162"), 9600, 45, Decimal("55.0")),
                    3: (Decimal("6"), 310, 17, Decimal("1.9"))}
        self.assertEqual(sorted(rows), [1, 2, 3])
        for no, (ha, zaguba, odziv, traenje) in expected.items():
            r = rows[no]
            self.assertEqual((r[9], r[10], r[13], r[14]), (ha, zaguba, odziv, traenje), no)

    def test_p2_angazman(self):
        rows = {(r[0], r[2]): r for r in table("p2-angazman")}
        self.assertEqual(rows[("7.1 Гасначи", "Професионални пожарникари")][3], 66)
        self.assertEqual(rows[("7.2 Возила", "Специјални")][3], 12)
        heli = rows[("7.2 Возила", "Хеликоптери")]
        self.assertEqual((heli[3], heli[4]), (2, 42))

    def test_p1_po_opstina(self):
        rows = {r[0]: r[1:] for r in table("p1-opstina")}
        self.assertEqual(rows["Центар"], [1, Decimal("85000.00"), Decimal("8.0")])
        self.assertEqual(rows["Аеродром"], [1, Decimal("420000.00"), Decimal("7.0")])
        self.assertEqual(rows["Сопиште"], [1, Decimal("1250000.00"), Decimal("14.0")])

    def test_year_filter(self):
        self.assertEqual(len(table("p1-pregled", 2026)), 3)
        self.assertEqual(table("p1-pregled", 2025), [])
        counts = {r[1]: r[2] for r in table("p1-pricina", 2025)}
        self.assertEqual(sum(counts.values()), 0)

    def test_sheets_without_document(self):  # checklist item 13
        self.assertEqual(len(table("p1-bez-dokument")), 3)
        sheet = Pozar.objects.get(godina=2026, reden_broj=2)
        Dokument.objects.create(pozar=sheet, ime_datoteka="a.pdf", pateka="2026/2/a.pdf")
        numbers = [r[2] for r in table("p1-bez-dokument")]
        self.assertEqual(numbers, [1, 3])

    def test_months_in_local_time(self):
        rows = {(r[0], r[1]): r[2] for r in table("p1-godina-mesec")}
        self.assertEqual(rows, {(2026, 1): 1, (2026, 3): 1, (2026, 7): 1})

    def test_pages_and_excel(self):
        login_fully(self.client, self.reader)
        self.assertEqual(self.client.get("/statistika/").status_code, 200)
        page = self.client.get("/statistika/p2-pregled/?godina=2026")
        self.assertContains(page, "15,50")
        self.assertContains(page, "9.600")
        self.assertContains(page, "6,0")  # duration keeps one decimal, as in Access
        self.assertContains(page, "55,0")
        response = self.client.get("/statistika/p1-opstina/excel/?godina=2026")
        self.assertEqual(response["Content-Type"], "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        from openpyxl import load_workbook

        ws = load_workbook(BytesIO(response.content)).active
        values = [[c.value for c in row] for row in ws.iter_rows()]
        self.assertIn(["Центар", 1, 85000.0, 8.0], values)
        self.assertEqual(values[-1][0], "Вкупно")
        self.assertTrue(AuditEntry.objects.filter(action="export", user=self.reader).exists())

    def test_no_role_no_statistics(self):
        login_fully(self.client, make_user("nikoj"))
        self.assertEqual(self.client.get("/statistika/").status_code, 403)
        self.assertEqual(self.client.get("/statistika/p1-opstina/excel/").status_code, 403)
