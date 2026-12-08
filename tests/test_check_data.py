import io
from datetime import date

from django.core.management import call_command
from django.test import TestCase

from smeni.days import set_shift
from smeni.models import Vraboten


def check():
    out = io.StringIO()
    try:
        call_command("check_data", stdout=out)
        code = 0
    except SystemExit as exc:
        code = exc.code
    return code, out.getvalue()


class CheckDataTests(TestCase):
    def test_clean_database_passes(self):
        v = Vraboten.objects.create(ime="Ана", prezime="Прва", smena_id=1)
        set_shift(v, 2, date(2026, 12, 1))
        code, out = check()
        self.assertEqual(code, 0, out)
        self.assertIn("No problems found", out)

    def test_bad_record_reported_without_its_value(self):
        v = Vraboten.objects.create(ime="Ана", prezime="Прва", smena_id=1)
        Vraboten.objects.filter(pk=v.pk).update(veroispoved="ТАЈНА-ВРЕДНОСТ")  # bypasses validation
        set_shift(v, 2, date(2026, 12, 1))
        Vraboten.objects.filter(pk=v.pk).update(smena_id=3)  # out of step with the dated history
        code, out = check()
        self.assertEqual(code, 1)
        self.assertIn(f"smeni.Vraboten.veroispoved: invalid_choice x1  ids: {v.pk}", out)
        self.assertIn("differs from the latest dated shift x1", out)
        self.assertNotIn("ТАЈНА", out)
