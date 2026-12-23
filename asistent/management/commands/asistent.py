"""
Check the assistant (docs/ASISTENT.md). On the brigade PC: sudo bppz-assistant check
"""

import anthropic
from django.conf import settings
from django.core.management import BaseCommand, CommandError

from asistent import razgovor


class Command(BaseCommand):
    help = "Is the assistant's key right, does the service answer, what was spent this month."

    def add_arguments(self, parser):
        parser.add_argument("what", choices=["check"])

    def handle(self, *args, **options):
        if not razgovor.enabled():
            raise CommandError("The assistant is off (no key). Turn it on with:  sudo bppz-assistant setup")
        try:
            razgovor.client().models.retrieve(razgovor.MODEL)  # free: no question is asked
        except anthropic.AuthenticationError:
            raise CommandError("The key is not accepted. Put it in again:  sudo bppz-assistant setup") from None
        except anthropic.APIConnectionError:
            raise CommandError("No connection to api.anthropic.com. Check the internet of this PC.") from None
        except anthropic.APIStatusError as err:
            raise CommandError(f"The service answered with an error: {err.message}") from None
        self.stdout.write("The key works and the service answers.")
        self.stdout.write(f"Spent this month: ${razgovor.spent_this_month():.2f} of ${settings.ASISTENT_MESECNO_USD:.2f}.")
        self.stdout.write("Now ask a question in the system: Асистент in the menu.")
