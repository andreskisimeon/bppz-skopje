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
