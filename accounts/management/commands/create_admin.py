import getpass
import os

from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError

from accounts.models import User
from accounts.roles import ADMINISTRATOR
from audit.context import acting_as


class Command(BaseCommand):
    help = (
        "Create the first administrator account (superuser + Administrator role). "
        "The password is temporary: 2-step setup and a password change follow at first login."
    )

    def add_arguments(self, parser):
        parser.add_argument("username")
        parser.add_argument("--first-name", default="")
        parser.add_argument("--last-name", default="")
        parser.add_argument("--password-env", help="Read the temporary password from this environment variable")

    def handle(self, username, first_name, last_name, password_env, **options):
        if User.objects.filter(username=username).exists():
            raise CommandError(f"User {username!r} already exists.")
        if password_env:
            password = os.environ.get(password_env) or ""
        else:
            password = getpass.getpass("Temporary password: ")
            if password != getpass.getpass("Again: "):
                raise CommandError("Passwords do not match.")
        user = User(username=username, first_name=first_name, last_name=last_name)
        try:
            validate_password(password, user)
        except ValidationError as exc:
            raise CommandError(" ".join(exc.messages)) from exc
        with acting_as("create_admin"):
            user.set_password(password)
            user.is_staff = True
            user.is_superuser = True
            user.must_change_password = True
            user.save()
            user.groups.add(Group.objects.get(name=ADMINISTRATOR))
        self.stdout.write(self.style.SUCCESS(f"Administrator {username!r} created. Log in at /login/ to set up 2-step."))
