"""
Fill a demo installation: codebooks, the 3 + 3 DEMO sheets from the Access package,
the commander's 240 demo firefighters with their exported absences, and one demo account per role.

Demo accounts share a fixed authenticator secret (printed by this command and in
docs/DEMO.md), so several testers can add the same account to their phones. Only for
DEMO_MODE installations with fake data.
"""

import base64
import os
import shutil
from pathlib import Path

from django.conf import settings
from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand, CommandError
from django_otp.plugins.otp_totp.models import TOTPDevice

from accounts import roles
from accounts.models import User
from audit.context import acting_as

DEMO_SECRET_B32 = "BPPZDEMOTESTPOZARIPPPPDEMOSKOPJE"  # 32 base32 chars = 20 bytes
DEMO_USERS = [
    ("demo-admin", "Демо", "Администратор", roles.ADMINISTRATOR, True),
    ("demo-komandant", "Демо", "Командант", roles.COMMANDER, True),
    ("demo-smena", "Демо", "Командир на смена 1", roles.SHIFT_LEADER, False),
    ("demo-vnes", "Демо", "Внесувач", roles.DATA_ENTRY, False),
    ("demo-citac", "Демо", "Само читање", roles.READ_ONLY, False),
]


# Named test accounts with simple passwords, requested by the brigade for the demo (2026-11-13).
# Created once; a password changed later in the demo is kept. Never created outside DEMO_MODE.
NAMED_USERS = [
    ("admin", "admin123", "Админ", "", roles.ADMINISTRATOR, True),
    ("Komandant", "Komandant123", "Командант", "", roles.COMMANDER, True),
    ("Komandir", "Komandir123", "Командир", "на смена", roles.SHIFT_LEADER, False),
]


def demo_password():
    return os.environ.get("DEMO_PASSWORD", "Demo-Pozari-2026")


class Command(BaseCommand):
    help = "Fill a DEMO installation with demo data and demo accounts (refuses unless DEMO_MODE=1)."

    def handle(self, *args, **options):
        if not settings.DEMO_MODE:
            raise CommandError("setup_demo runs only with DEMO_MODE=1 (it creates accounts with published passwords).")
        from codebooks.importer import compare_or_import
        from p1.access_import import import_p1
        from p2.access_import import import_p2
        from smeni.demo import create_commander_leaves, create_demo_employees
        from aktivni.demo import create_demo_fires
        from vozila.demo import create_demo_vehicles

        compare_or_import(apply=True, rename=False)  # keep names edited in the admin panel
        accdb = Path(settings.BASE_DIR) / "reference/access-tppe/Demo/TPPE_Pozari_Data_DEMO.accdb"
        if shutil.which("mdb-export") and accdb.exists():
            import_p1(accdb, log=lambda *a: None)
            import_p2(accdb, log=lambda *a: None)
        else:
            self.stdout.write(self.style.WARNING("mdbtools not installed: DEMO sheets skipped."))
        create_demo_employees(with_absences=False)  # absences: the commander's own export below
        create_commander_leaves()
        create_demo_fires()
        create_demo_vehicles()
        key = base64.b32decode(DEMO_SECRET_B32).hex()
        with acting_as("setup_demo"):
            for username, first, last, role, staff in DEMO_USERS:
                user, created = User.objects.get_or_create(username=username, defaults={"first_name": first, "last_name": last})
                if created:
                    user.set_password(demo_password())
                user.is_staff = staff
                user.must_change_password = False
                user.smena_id = 1 if role == roles.SHIFT_LEADER else None
                user.save()
                user.groups.set([Group.objects.get(name=role)])
                TOTPDevice.objects.update_or_create(user=user, name="demo", defaults={"key": key, "confirmed": True})
            for username, password, first, last, role, staff in NAMED_USERS:
                user, created = User.objects.get_or_create(
                    username=username, defaults={"first_name": first, "last_name": last}
                )
                if created:
                    user.set_password(password)
                user.is_staff = staff
                user.must_change_password = False
                user.smena_id = 1 if role == roles.SHIFT_LEADER else None  # Komandir: commander of shift 1
                user.save()
                user.groups.set([Group.objects.get(name=role)])
        self.stdout.write(self.style.SUCCESS("Demo ready."))
        self.stdout.write(f"Accounts: {', '.join(u[0] for u in DEMO_USERS)}; password from DEMO_PASSWORD")
        self.stdout.write(f"Authenticator secret (same for all demo accounts): {DEMO_SECRET_B32}")
