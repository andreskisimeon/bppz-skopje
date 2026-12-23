"""
Check the assistant (docs/ASISTENT.md). On the brigade PC: sudo bppz-assistant check
"""

from django.core.management import BaseCommand, CommandError

from asistent import razgovor, usluga

USED_UP = "the key works, but today's free limit is used up."


class Command(BaseCommand):
    help = "Is the assistant's key right, does the service answer, what was spent this month."

    def add_arguments(self, parser):
        parser.add_argument("what", choices=["check"])

    def handle(self, *args, **options):
        services = usluga.services()
        if not services:
            raise CommandError("The assistant is off (no key). Turn it on with:  sudo bppz-assistant setup")
        problems = []
        for n, kind in enumerate(services):
            name = f"{'Backup' if n else 'First'}: {kind.__name__.removesuffix('Backup')}, {kind.model}"
            problem = self.problem(kind)
            if problem and n == 0 and problem != USED_UP:
                raise CommandError(problem)
            self.stdout.write(f"{name}: {problem or 'the key works and it answers.'}")
            problems.append(problem)
        if not any(p in (None, USED_UP) for p in problems[1:]) and len(services) > 1:
            self.stdout.write("There is no working backup: when the day's limit is used up, the assistant waits for the next day.")
        if any(not s.free for s in services):
            self.stdout.write(f"Spent this month: ${razgovor.spent_this_month():.2f} of ${razgovor.limit():.2f}.")
        self.stdout.write("Now ask a question in the system: Асистент in the menu.")

    @staticmethod
    def problem(kind):
        name = kind.__name__.removesuffix("Backup")
        try:
            kind().check()
        except Exception as err:
            says = kind.explain(err)
            if getattr(err, "day_used_up", False):
                return USED_UP
            if getattr(err, "blocked", False):
                return (f"The key is right, but the model {kind.model} is switched off in the Groq account. Allow it at "
                        "https://console.groq.com/settings/limits and check again.")
            if says == usluga.BAD_KEY:
                return f"{name} does not accept the key. Put it in again:  sudo bppz-assistant setup"
            if says in (usluga.NO_LINK, usluga.SLOW):
                return f"No connection to {name}. Check the internet of this PC."
            return f"{name} answered with an error: {err}"
