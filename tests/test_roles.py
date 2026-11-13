from django.contrib.auth.models import Group
from django.test import TestCase

from accounts import roles
from codebooks.models import CODEBOOK_MODELS

from .helpers import make_user


class RoleTests(TestCase):
    def test_five_roles_exist(self):
        self.assertEqual(set(Group.objects.values_list("name", flat=True)), set(roles.ROLE_ORDER))

    def test_permissions(self):
        admin = make_user("a", roles=[roles.ADMINISTRATOR])
        commander = make_user("k", roles=[roles.COMMANDER])
        reader = make_user("r", roles=[roles.READ_ONLY])
        for m in CODEBOOK_MODELS:
            name = m._meta.model_name
            self.assertTrue(admin.has_perm(f"codebooks.change_{name}"))
            self.assertTrue(reader.has_perm(f"codebooks.view_{name}"))
            self.assertFalse(reader.has_perm(f"codebooks.change_{name}"))
            self.assertFalse(commander.has_perm(f"codebooks.change_{name}"))
        self.assertTrue(commander.has_perm("audit.view_auditentry"))
        self.assertFalse(reader.has_perm("audit.view_auditentry"))
        self.assertFalse(admin.has_perm("accounts.delete_user"))
        self.assertFalse(admin.has_perm("audit.change_auditentry"))

    def test_sync_is_idempotent(self):
        before = {g.name: set(g.permissions.values_list("id", flat=True)) for g in Group.objects.all()}
        roles.sync_roles()
        after = {g.name: set(g.permissions.values_list("id", flat=True)) for g in Group.objects.all()}
        self.assertEqual(before, after)
