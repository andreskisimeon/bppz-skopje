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
        self.assertContains(page, "Демо верзија со измислени податоци")
        self.assertRedirects(self.client.get("/password/"), "/")


class ErrorPageTests(TestCase):
    def test_403_in_macedonian(self):
        login_fully(self.client, User.objects.create_user("x", password="Tocna-Lozinka-2026!", must_change_password=False))
        response = self.client.get("/p1/")
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Немате пристап", status_code=403)


class DemoWithoutTwoStepTests(TestCase):
    """In a DEMO installation the authenticator step can be off; never in production."""

    def setUp(self):
        self.user = User.objects.create_user("demo-x", password="Tocna-Lozinka-2026!", must_change_password=False)

    @override_settings(DEMO_MODE=True, TWO_STEP_REQUIRED=False)
    def test_password_is_enough_in_demo(self):
        response = self.client.post("/login/", {"username": "demo-x", "password": "Tocna-Lozinka-2026!", "next": "/p1/"})
        self.assertRedirects(response, "/p1/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/").status_code, 200)
        self.assertEqual(self.client.get("/login/setup/").status_code, 302)
        self.assertFalse(TOTPDevice.objects.filter(user=self.user).exists())

    @override_settings(DEMO_MODE=True, TWO_STEP_REQUIRED=False)
    def test_wrong_password_still_refused(self):
        self.client.post("/login/", {"username": "demo-x", "password": "pogresna"})
        self.assertEqual(self.client.get("/").status_code, 302)

    def test_settings_rule(self):
        import importlib
        import os

        from config import settings as s

        old = dict(os.environ)
        try:
            for demo, req, expected in [("0", None, True), ("", None, True), ("0", "0", False), ("1", None, False), ("1", "1", True), ("", "1", True)]:
                os.environ["DJANGO_DEBUG"] = "1"
                os.environ["DEMO_MODE"] = demo
                os.environ.pop("REQUIRE_TWO_STEP", None)
                if req is not None:
                    os.environ["REQUIRE_TWO_STEP"] = req
                self.assertEqual(importlib.reload(s).TWO_STEP_REQUIRED, expected, (demo, req))
        finally:
            os.environ.clear()
            os.environ.update(old)
            importlib.reload(s)

    def test_production_still_needs_the_code(self):
        response = self.client.post("/login/", {"username": "demo-x", "password": "Tocna-Lozinka-2026!"})
        self.assertRedirects(response, "/login/setup/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/").status_code, 302)


class NamedDemoAccountTests(TestCase):
    @override_settings(DEMO_MODE=True)
    def test_three_named_accounts(self):
        call_command("setup_demo", stdout=open("/dev/null", "w"))
        expected = {"admin": ("admin123", "Администратор"), "Komandant": ("Komandant123", "Командант"),
                    "Komandir": ("Komandir123", "Командир на смена")}
        for username, (password, role) in expected.items():
            user = User.objects.get(username=username)
            self.assertTrue(user.check_password(password), username)
            self.assertEqual([g.name for g in user.groups.all()], [role])
            self.assertFalse(user.is_superuser)
        # A password changed in the demo survives the next start.
        u = User.objects.get(username="Komandir")
        u.set_password("Nova-Lozinka-12345")
        u.save()
        call_command("setup_demo", stdout=open("/dev/null", "w"))
        u.refresh_from_db()
        self.assertTrue(u.check_password("Nova-Lozinka-12345"))

    @override_settings(DEMO_MODE=True, TWO_STEP_REQUIRED=False)
    def test_login_with_simple_password(self):
        call_command("setup_demo", stdout=open("/dev/null", "w"))
        response = self.client.post("/login/", {"username": "Komandant", "password": "Komandant123"})
        self.assertRedirects(response, "/", fetch_redirect_response=False)
        self.assertEqual(self.client.get("/admin/audit/auditentry/").status_code, 200)

    def test_not_created_outside_demo(self):
        with self.assertRaises(CommandError):
            call_command("setup_demo", stdout=open("/dev/null", "w"))
        self.assertFalse(User.objects.filter(username__in=["admin", "Komandant", "Komandir"]).exists())


class DatabaseUrlTests(TestCase):
    def test_external_database_url_wins(self):
        import importlib
        import os

        from config import settings as s

        old = dict(os.environ)
        try:
            os.environ.update({"DJANGO_DEBUG": "1", "DATABASE_URL": "postgres://render:pw@render-host:5432/renderdb",
                               "EXTERNAL_DATABASE_URL": "postgres://neon:p%40ss@ep-x.eu-central-1.aws.neon.tech/neondb"})
            db = importlib.reload(s).DATABASES["default"]
            self.assertEqual((db["HOST"], db["NAME"], db["USER"], db["PASSWORD"]),
                             ("ep-x.eu-central-1.aws.neon.tech", "neondb", "neon", "p@ss"))
            del os.environ["EXTERNAL_DATABASE_URL"]
            self.assertEqual(importlib.reload(s).DATABASES["default"]["HOST"], "render-host")
        finally:
            os.environ.clear()
            os.environ.update(old)
            importlib.reload(s)
