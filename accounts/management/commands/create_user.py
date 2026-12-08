import secrets

from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from accounts.roles import COMMANDER, SHIFT_LEADER
from audit.context import acting_as

ROLES = {"komandant": COMMANDER, "komandir": SHIFT_LEADER}


class Command(BaseCommand):
    help = ("Create a login for the Commandant (--role komandant) or a shift commander (--role komandir --smena N). "
            "Prints a random temporary password once; the person sets their own at first login.")

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--role", required=True, choices=sorted(ROLES))
        parser.add_argument("--smena", type=int, choices=[1, 2, 3, 4])
        parser.add_argument("--first-name", default="")
        parser.add_argument("--last-name", default="")

    def handle(self, username, role, smena, first_name, last_name, **options):
        if (role == "komandir") != (smena is not None):
            raise CommandError("--smena 1-4 is needed for a shift commander, and only for one.")
        if User.objects.filter(username__iexact=username).exists():
            raise CommandError(f"User {username!r} already exists.")
        user = User(username=username, first_name=first_name, last_name=last_name, smena_id=smena,
                    must_change_password=True, is_staff=role == "komandant")  # staff: opens the activity log
        password = secrets.token_urlsafe(12)  # 16 characters
        validate_password(password, user)
        with acting_as("create_user"):
            user.set_password(password)
            user.save()
            user.groups.add(Group.objects.get(name=ROLES[role]))
        where = f", shift {smena}" if smena else ""
        self.stdout.write(self.style.SUCCESS(f"{username} ({ROLES[role]}{where}): temporary password  {password}"))
