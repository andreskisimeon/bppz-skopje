from django.test import TestCase


class SecurityHeaderTests(TestCase):
    def test_headers_on_login_page(self):
        r = self.client.get("/login/")
        self.assertEqual(r.status_code, 200)
        self.assertIn("frame-ancestors 'none'", r["Content-Security-Policy"])
        self.assertEqual(r["X-Robots-Tag"], "noindex, nofollow, noarchive")
        self.assertEqual(r["X-Frame-Options"], "DENY")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")
        self.assertIn("no-store", r["Cache-Control"])
        self.assertContains(r, '<meta name="robots" content="noindex, nofollow">')

    def test_robots_txt_blocks_everything(self):
        r = self.client.get("/robots.txt")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.content.decode(), "User-agent: *\nDisallow: /\n")

    def test_no_self_registration(self):
        for url in ["/register/", "/signup/", "/accounts/signup/"]:
            self.assertNotEqual(self.client.get(url).status_code, 200, url)


class PlainHttpLanSettingTests(TestCase):
    """DJANGO_PLAIN_HTTP_LAN: plain http on the brigade's local network; never on Render."""

    def settings_with(self, **env):
        import json
        import os
        import subprocess
        import sys

        code = ("import json, django; from django.conf import settings as s; django.setup(); "
                "print(json.dumps([s.SESSION_COOKIE_SECURE, s.SESSION_COOKIE_NAME, getattr(s, 'SECURE_SSL_REDIRECT', False)]))")
        full = {**os.environ, "DJANGO_SETTINGS_MODULE": "config.settings", "DJANGO_SECRET_KEY": "x" * 50,
                "POSTGRES_PASSWORD": "x", "DJANGO_DEBUG": "0", **env}
        r = subprocess.run([sys.executable, "-c", code], env=full, capture_output=True, text=True)
        return r.returncode, (json.loads(r.stdout) if r.returncode == 0 else r.stderr)

    def test_production_default_is_https_only(self):
        self.assertEqual(self.settings_with(DJANGO_PLAIN_HTTP_LAN="0"), (0, [True, "__Host-sessionid", True]))

    def test_local_network_switch(self):
        self.assertEqual(self.settings_with(DJANGO_PLAIN_HTTP_LAN="1"), (0, [False, "sessionid", False]))

    def test_refused_on_render(self):
        code, err = self.settings_with(DJANGO_PLAIN_HTTP_LAN="1", RENDER_EXTERNAL_HOSTNAME="x.onrender.com")
        self.assertNotEqual(code, 0)
        self.assertIn("local network only", err)
