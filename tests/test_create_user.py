import io

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from accounts import roles
from accounts.models import User


class CreateUserCommandTests(TestCase):
    def run_cmd(self, *args):
        out = io.StringIO()
        call_command("create_user", *args, stdout=out)
        return out.getvalue()

    def test_commandant_and_shift_commander(self):
        out = self.run_cmd("Komandant", "--role", "komandant")
        self.run_cmd("Komandir2", "--role", "komandir", "--smena", "2")
        k, s = User.objects.get(username="Komandant"), User.objects.get(username="Komandir2")
        self.assertEqual([g.name for g in k.groups.all()], [roles.COMMANDER])
        self.assertEqual(([g.name for g in s.groups.all()], s.smena_id), ([roles.SHIFT_LEADER], 2))
        self.assertTrue(k.must_change_password and not k.is_superuser and k.is_staff and not s.is_staff)
        self.assertTrue(k.check_password(out.split()[-1]))  # the printed temporary password works

    def test_wrong_input(self):
        for args in (["X", "--role", "komandir"], ["Y", "--role", "komandant", "--smena", "1"]):
            with self.assertRaises(CommandError):
                self.run_cmd(*args)
        self.run_cmd("Komandant", "--role", "komandant")
        with self.assertRaises(CommandError):
            self.run_cmd("komandant", "--role", "komandant")
        self.assertEqual(User.objects.count(), 1)
