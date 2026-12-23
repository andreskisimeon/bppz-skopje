"""
Check the assistant (docs/ASISTENT.md). On the brigade PC: sudo bppz-assistant check
"""

from django.core.management import BaseCommand, CommandError

from asistent import razgovor, usluga


class Command(BaseCommand):
    help = "Is the assistant's key right, does the service answer, what was spent this month."

    def add_arguments(self, parser):
        parser.add_argument("what", choices=["check"])

    def handle(self, *args, **options):
        kind = usluga.kind()
        if kind is None:
            raise CommandError("The assistant is off (no key). Turn it on with:  sudo bppz-assistant setup")
        name = kind.__name__
        try:
            kind().check()
        except Exception as err:
            says = kind.explain(err)
            if getattr(err, "code", "").startswith("model_permission"):
                raise CommandError(f"The key is right, but the model {kind.model} is switched off in the Groq account. Allow it at "
                                   "https://console.groq.com/settings/limits and check again.") from None
            if says == usluga.BAD_KEY:
                raise CommandError(f"{name} does not accept the key. Put it in again:  sudo bppz-assistant setup") from None
            if says in (usluga.NO_LINK, usluga.SLOW):
                raise CommandError(f"No connection to {name}. Check the internet of this PC.") from None
            raise CommandError(f"{name} answered with an error: {err}") from None
        self.stdout.write(f"The key works and {name} answers.")
        if not kind.free:
            self.stdout.write(f"Spent this month: ${razgovor.spent_this_month():.2f} of ${razgovor.limit():.2f}.")
        self.stdout.write("Now ask a question in the system: Асистент in the menu.")
