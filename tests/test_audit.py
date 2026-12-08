from django.db import DatabaseError, transaction
from django.test import TestCase

from accounts import roles
from audit.models import AuditEntry
from codebooks.models import Opstina

from .helpers import PASSWORD, login_fully, make_user

A = AuditEntry.Action


class AuditTests(TestCase):
    def setUp(self):
        self.admin = make_user("admin", roles=[roles.ADMINISTRATOR], is_staff=True)
        login_fully(self.client, self.admin)

    def test_codebook_changes_are_logged_with_user_and_diff(self):
        self.client.post("/admin/codebooks/opstina/add/", {"sifra": 50, "naziv": "Тест", "aktiven": "on"})
        created = AuditEntry.objects.get(action=A.CREATE, object_id="50")
        self.assertEqual(created.user, self.admin)
        self.assertEqual(created.changes["naziv"], [None, "Тест"])
        self.assertEqual(created.ip_address, "127.0.0.1")

        self.client.post("/admin/codebooks/opstina/50/change/", {"naziv": "Тест 2"})
        updated = AuditEntry.objects.get(action=A.UPDATE, object_id="50")
        self.assertEqual(updated.changes, {"naziv": ["Тест", "Тест 2"], "aktiven": [True, False]})

        self.assertEqual(self.client.post("/admin/codebooks/opstina/50/delete/", {"post": "yes"}).status_code, 403)
        login_fully(self.client, make_user("root", is_staff=True, is_superuser=True))  # only a superuser deletes
        self.client.post("/admin/codebooks/opstina/50/delete/", {"post": "yes"})
        deleted = AuditEntry.objects.get(action=A.DELETE, object_id="50")
        self.assertEqual(deleted.changes["naziv"], ["Тест 2", None])
        self.assertFalse(Opstina.objects.filter(sifra=50).exists())

    def test_password_hash_never_logged(self):
        make_user("marko")
        entry = AuditEntry.objects.filter(action=A.CREATE, object_repr__contains="marko").get()
        self.assertNotIn("password", entry.changes)
        self.assertNotIn("pbkdf2", str(entry.changes))
        self.assertNotIn(PASSWORD, str(entry.changes))

    def test_log_is_append_only(self):
        entry = AuditEntry.objects.first()
        with self.assertRaises(DatabaseError), transaction.atomic():
            AuditEntry.objects.filter(pk=entry.pk).update(username="x")
        with self.assertRaises(DatabaseError), transaction.atomic():
            AuditEntry.objects.filter(pk=entry.pk).delete()
        self.assertTrue(AuditEntry.objects.filter(pk=entry.pk).exists())

    def test_admin_log_is_read_only(self):
        entry = AuditEntry.objects.first()
        self.assertEqual(self.client.get("/admin/audit/auditentry/").status_code, 200)
        self.assertEqual(self.client.get("/admin/audit/auditentry/add/").status_code, 403)
        self.assertEqual(self.client.get(f"/admin/audit/auditentry/{entry.pk}/delete/").status_code, 403)

    def test_commander_can_read_log(self):
        commander = make_user("komandir", roles=[roles.COMMANDER], is_staff=True)
        login_fully(self.client, commander)
        self.assertEqual(self.client.get("/admin/audit/auditentry/").status_code, 200)
        self.assertEqual(self.client.get("/admin/codebooks/opstina/add/").status_code, 403)
