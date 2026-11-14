from django.test import TestCase, override_settings
from django.urls import reverse
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts import roles
from audit.models import AuditEntry

from .helpers import PASSWORD, add_device, code_for, login_fully, make_user

A = AuditEntry.Action


class LoginFlowTests(TestCase):
    def login_password(self, username="petar", password=PASSWORD, **extra):
        return self.client.post(reverse("accounts:login"), {"username": username, "password": password, **extra})

    def test_every_page_requires_login(self):
        for url in ["/", "/sifrarnici/", "/sifrarnici/lkp_opstina/", "/admin/", "/admin/codebooks/opstina/"]:
            response = self.client.get(url)
            self.assertEqual(response.status_code, 302, url)
            self.assertTrue(response["Location"].startswith(reverse("accounts:login")), url)

    def test_password_alone_is_not_enough(self):
        user = make_user()
        add_device(user)
        response = self.login_password()
        self.assertRedirects(response, reverse("accounts:verify"))
        for url in ["/", "/sifrarnici/", "/admin/"]:
            self.assertRedirects(self.client.get(url), reverse("accounts:verify"), fetch_redirect_response=False)

    def test_wrong_password(self):
        make_user()
        response = self.login_password(password="pogresna")
        self.assertEqual(response.status_code, 200)
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertTrue(AuditEntry.objects.filter(action=A.LOGIN_FAILED, username="petar").exists())

    def test_full_login_with_code(self):
        user = make_user()
        device = add_device(user)
        self.login_password(next="/sifrarnici/")
        response = self.client.post(reverse("accounts:verify"), {"token": code_for(device)})
        self.assertRedirects(response, "/sifrarnici/")
        self.assertEqual(self.client.get("/").status_code, 200)
        actions = list(AuditEntry.objects.filter(user=user).values_list("action", flat=True))
        self.assertIn(A.LOGIN_PASSWORD, actions)
        self.assertIn(A.LOGIN_2STEP, actions)

    def test_wrong_code_is_refused_and_logged(self):
        user = make_user()
        device = add_device(user)
        self.login_password()
        bad = f"{(int(code_for(device)) + 1) % 1000000:06d}"
        response = self.client.post(reverse("accounts:verify"), {"token": bad})
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Погрешен код")
        self.assertRedirects(self.client.get("/"), reverse("accounts:verify"), fetch_redirect_response=False)
        self.assertTrue(AuditEntry.objects.filter(user=user, action=A.LOGIN_2STEP_FAILED).exists())

    def test_wrong_codes_are_throttled(self):
        user = make_user()
        device = add_device(user)
        self.login_password()
        bad = f"{(int(code_for(device)) + 1) % 1000000:06d}"
        self.client.post(reverse("accounts:verify"), {"token": bad})
        # Right after a failure the device is locked for a while, even for the right code.
        response = self.client.post(reverse("accounts:verify"), {"token": code_for(device)})
        self.assertContains(response, "Премногу погрешни кодови")

    def test_first_login_enrols_authenticator(self):
        user = make_user()
        response = self.login_password()
        self.assertRedirects(response, reverse("accounts:setup"))
        page = self.client.get(reverse("accounts:setup"))
        self.assertContains(page, "<svg")
        device = TOTPDevice.objects.get(user=user, confirmed=False)
        # Reloading the page keeps the same secret.
        self.client.get(reverse("accounts:setup"))
        self.assertEqual(TOTPDevice.objects.filter(user=user).count(), 1)
        response = self.client.post(reverse("accounts:setup"), {"token": code_for(device)})
        self.assertRedirects(response, reverse("core:home"))
        device.refresh_from_db()
        self.assertTrue(device.confirmed)
        self.assertTrue(AuditEntry.objects.filter(user=user, action=A.TWO_STEP_ENROLLED).exists())

    def test_setup_not_reachable_once_enrolled(self):
        user = make_user()
        add_device(user)
        self.login_password()
        self.assertRedirects(self.client.get(reverse("accounts:setup")), reverse("accounts:verify"))

    def test_temporary_password_must_be_changed(self):
        user = make_user(must_change_password=True)
        device = add_device(user)
        self.login_password()
        response = self.client.post(reverse("accounts:verify"), {"token": code_for(device)})
        self.assertRedirects(response, reverse("accounts:password_change"))
        self.assertRedirects(self.client.get("/sifrarnici/"), reverse("accounts:password_change"))
        new = "Nova-Dolga-Lozinka-77"
        response = self.client.post(
            reverse("accounts:password_change"),
            {"old_password": PASSWORD, "new_password1": new, "new_password2": new},
        )
        self.assertRedirects(response, reverse("core:home"))
        user.refresh_from_db()
        self.assertFalse(user.must_change_password)
        self.assertTrue(user.check_password(new))
        # Still logged in with both steps after the change.
        self.assertEqual(self.client.get("/sifrarnici/").status_code, 200)
        entry = AuditEntry.objects.filter(user=user, action=A.PASSWORD_CHANGED).get()
        self.assertNotIn(new, str(entry.changes))

    def test_short_password_rejected(self):
        user = make_user()
        login_fully(self.client, user)
        response = self.client.post(
            reverse("accounts:password_change"),
            {"old_password": PASSWORD, "new_password1": "kratka1", "new_password2": "kratka1"},
        )
        self.assertEqual(response.status_code, 200)
        user.refresh_from_db()
        self.assertTrue(user.check_password(PASSWORD))

    def test_logout(self):
        user = make_user()
        login_fully(self.client, user)
        self.client.post(reverse("accounts:logout"))
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertTrue(AuditEntry.objects.filter(user=user, action=A.LOGOUT).exists())

    def test_open_redirect_blocked(self):
        user = make_user()
        device = add_device(user)
        self.login_password(next="https://evil.example/")
        response = self.client.post(reverse("accounts:verify"), {"token": code_for(device)})
        self.assertRedirects(response, reverse("core:home"))


@override_settings(AXES_FAILURE_LIMIT=3)
class LockoutTests(TestCase):
    def test_account_locked_after_failures(self):
        user = make_user()
        for _ in range(3):
            self.client.post(reverse("accounts:login"), {"username": "petar", "password": "pogresna"})
        response = self.client.post(reverse("accounts:login"), {"username": "petar", "password": PASSWORD})
        self.assertEqual(response.status_code, 429)
        self.assertContains(response, "Привремено заклучено", status_code=429)
        self.assertFalse(response.wsgi_request.user.is_authenticated)
        self.assertTrue(AuditEntry.objects.filter(action=AuditEntry.Action.LOCKED_OUT, username="petar").exists())
        self.assertIsNotNone(user)


class SessionTests(TestCase):
    def test_idle_timeout_settings(self):
        from django.conf import settings

        self.assertEqual(settings.SESSION_COOKIE_AGE, 30 * 60)
        self.assertTrue(settings.SESSION_SAVE_EVERY_REQUEST)
        self.assertTrue(settings.SESSION_EXPIRE_AT_BROWSER_CLOSE)


class AdminAccessTests(TestCase):
    def test_admin_needs_staff_and_two_step(self):
        admin_user = make_user("admin", roles=[roles.ADMINISTRATOR], is_staff=True)
        self.client.force_login(admin_user)  # password step only
        self.assertEqual(self.client.get("/admin/").status_code, 302)
        login_fully(self.client, admin_user)
        self.assertEqual(self.client.get("/admin/").status_code, 200)

    def test_non_staff_cannot_open_admin(self):
        user = make_user(roles=[roles.DATA_ENTRY])
        login_fully(self.client, user)
        response = self.client.get("/admin/", follow=True)
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, "Немате пристап", status_code=403)

    def test_admin_cannot_delete_users_or_grant_superuser(self):
        admin_user = make_user("admin", roles=[roles.ADMINISTRATOR], is_staff=True)
        other = make_user("marko")
        login_fully(self.client, admin_user)
        page = self.client.get(f"/admin/accounts/user/{other.pk}/change/")
        self.assertEqual(page.status_code, 200)
        self.assertNotContains(page, 'name="is_superuser"')
        self.assertEqual(self.client.get(f"/admin/accounts/user/{other.pk}/delete/").status_code, 403)

    def test_admin_cannot_take_over_a_superuser(self):
        admin_user = make_user("admin", roles=[roles.ADMINISTRATOR], is_staff=True)
        root = make_user("root", is_staff=True, is_superuser=True)
        add_device(root)
        old_hash = root.password
        login_fully(self.client, admin_user)
        response = self.client.post(f"/admin/accounts/user/{root.pk}/password/",
                                    {"password1": "Novapass-2026!x", "password2": "Novapass-2026!x"})
        self.assertIn(response.status_code, (302, 403))
        root.refresh_from_db()
        self.assertEqual(root.password, old_hash)
        self.client.post("/admin/accounts/user/", {"action": "reset_two_step", "_selected_action": [root.pk]})
        self.assertTrue(TOTPDevice.objects.filter(user=root).exists())

    def test_reset_two_step(self):
        admin_user = make_user("admin", roles=[roles.ADMINISTRATOR], is_staff=True)
        other = make_user("marko")
        add_device(other)
        login_fully(self.client, admin_user)
        self.client.post(
            "/admin/accounts/user/",
            {"action": "reset_two_step", "_selected_action": [other.pk]},
        )
        self.assertFalse(TOTPDevice.objects.filter(user=other).exists())
        self.assertTrue(AuditEntry.objects.filter(action=AuditEntry.Action.TWO_STEP_RESET, object_id=str(other.pk)).exists())

    def test_admin_password_reset_forces_change(self):
        admin_user = make_user("admin", roles=[roles.ADMINISTRATOR], is_staff=True)
        other = make_user("marko")
        login_fully(self.client, admin_user)
        new = "Privremena-Lozinka-55"
        response = self.client.post(
            f"/admin/accounts/user/{other.pk}/password/",
            {"password1": new, "password2": new, "usable_password": "true"},
        )
        self.assertEqual(response.status_code, 302)
        other.refresh_from_db()
        self.assertTrue(other.check_password(new))
        self.assertTrue(other.must_change_password)


class AdminHardeningTests(TestCase):
    def test_totp_device_admin_hidden(self):
        admin_user = make_user("root", roles=[roles.ADMINISTRATOR], is_staff=True, is_superuser=True)
        login_fully(self.client, admin_user)
        self.assertNotContains(self.client.get("/admin/"), "otp_totp")
        self.assertEqual(self.client.get("/admin/otp_totp/totpdevice/").status_code, 404)

    def test_admin_password_link_uses_audited_view(self):
        admin_user = make_user("root", roles=[roles.ADMINISTRATOR], is_staff=True)
        login_fully(self.client, admin_user)
        self.assertRedirects(self.client.get("/admin/password_change/"), reverse("accounts:password_change"))
