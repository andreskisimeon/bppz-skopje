from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts.models import User
from p1.models import Pozar
from smeni.models import Vraboten

from .helpers import login_fully
from .test_p1 import HAS_MDBTOOLS


class DemoSetupTests(TestCase):
    def test_refused_outside_demo_mode(self):
        with self.assertRaises(CommandError):
            call_command("setup_demo", stdout=open("/dev/null", "w"))
        self.assertFalse(User.objects.filter(username__startswith="demo-").exists())

    @override_settings(DEMO_MODE=True)
    def test_demo_data_and_accounts(self):
        call_command("setup_demo", stdout=open("/dev/null", "w"))
        call_command("setup_demo", stdout=open("/dev/null", "w"))  # idempotent
        users = User.objects.filter(username__startswith="demo-")
        self.assertEqual(users.count(), 5)
        self.assertFalse(users.filter(is_superuser=True).exists())
        self.assertEqual(TOTPDevice.objects.filter(user__in=users, confirmed=True).count(), 5)
        self.assertEqual(Vraboten.objects.count(), 240)
        if HAS_MDBTOOLS:
            self.assertEqual(Pozar.objects.count(), 3)
        citac = users.get(username="demo-citac")
        self.assertTrue(citac.check_password("Demo-Pozari-2026"))
        login_fully(self.client, citac)
        page = self.client.get("/")
        self.assertContains(page, "ДЕМО верзија за тестирање")
        self.assertRedirects(self.client.get("/password/"), "/")


class ErrorPageTests(TestCase):
    def test_403_in_macedonian(self):
        login_fully(self.client, User.objects.create_user("x", password="Tocna-Lozinka-2026!", must_change_password=False))
        response = self.client.get("/p1/")
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Немате пристап", status_code=403)
