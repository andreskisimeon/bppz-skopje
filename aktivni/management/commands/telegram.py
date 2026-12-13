"""
Set up the Telegram bot (docs/TELEGRAM.md). On the brigade PC through `bppz-telegram`:

    bppz-telegram check            is the token right, which group each shift has
    bppz-telegram groups           the groups the bot was added to, with their ids
    bppz-telegram set 1 -100123    shift 1 sends to that group (set 1 "" clears it)
    bppz-telegram test 1           a test message to shift 1's group
    bppz-telegram setup            guided: link each group to its shift, test to the shift on duty now
"""

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from aktivni import telegram
from smeni.models import Smena


class Command(BaseCommand):
    help = "Telegram bot: check, groups, set <shift> <chat id>, test <shift>, setup."

    def add_arguments(self, parser):
        parser.add_argument("action", choices=["check", "groups", "set", "test", "setup"])
        parser.add_argument("smena", nargs="?", type=int)
        parser.add_argument("chat_id", nargs="?")

    def handle(self, action, smena=None, chat_id=None, **options):
        if not telegram.enabled():
            raise CommandError("No bot token. Put it in with:  sudo bppz-telegram token")
        try:
            getattr(self, f"do_{action}")(smena, chat_id)
        except telegram.TelegramError as e:
            raise CommandError(f"Telegram: {e}") from None

    def _shift(self, smena):
        if smena is None:
            raise CommandError("Which shift? 1, 2, 3 or 4.")
        try:
            return Smena.objects.get(broj=smena)
        except Smena.DoesNotExist:
            raise CommandError(f"There is no shift {smena}.") from None

    def do_check(self, smena, chat_id):
        me = telegram.call("getMe")
        self.stdout.write(self.style.SUCCESS(f"Token OK: bot @{me['username']} ({me['first_name']})"))
        for s in Smena.objects.order_by("broj"):
            self.stdout.write(f"  {s}: {s.telegram_chat_id or 'no group set'}")

    def _chats(self):
        """The groups the bot has seen (added to, or a message in them) in the last 24 hours: {id: title}."""
        chats = {}
        for u in telegram.call("getUpdates", allowed_updates=["message", "my_chat_member"]):
            for key in ("message", "my_chat_member"):
                chat = (u.get(key) or {}).get("chat")
                if chat and chat["type"] in ("group", "supergroup"):
                    chats[str(chat["id"])] = chat.get("title", "")
        return chats

    def do_setup(self, smena, chat_id):
        """Guided: which shift each group is, then a test message to the shift on duty now."""
        from aktivni.duty import on_duty

        me = telegram.call("getMe")
        bot = me["username"]
        self.stdout.write(self.style.SUCCESS(f"Bot @{bot} is ready.\n"))
        shifts = {s.broj: s for s in Smena.objects.order_by("broj")}
        while True:
            chats = self._chats()
            known = {s.telegram_chat_id: s for s in shifts.values() if s.telegram_chat_id}
            for cid, s in known.items():
                chats.setdefault(cid, f"(already set for {s})")
            if chats:
                break
            self.stdout.write(f"The bot is not in any group yet. In Telegram, in each squad's group:\n"
                              f"  1. group name -> Add members -> @{bot}\n"
                              f"  2. write in the group:  /start@{bot}\n")
            if self._ask("Press Enter when done (or q to stop): ").lower() == "q":
                return
        self.stdout.write("Groups the bot is in:")
        for cid, title in chats.items():
            now = known.get(cid)
            answer = self._ask(f"  {title}  [{cid}]\n    which shift is this group? 1-4"
                               f"{f' (Enter keeps {now.broj})' if now else ' (Enter: none)'}: ")
            if not answer:
                continue
            if answer not in {"1", "2", "3", "4"}:
                self.stdout.write(self.style.WARNING("    skipped: answer 1, 2, 3 or 4"))
                continue
            for other in shifts.values():  # one group belongs to one shift
                if other.telegram_chat_id == cid and other.broj != int(answer):
                    other.telegram_chat_id = ""
                    other.save(update_fields=["telegram_chat_id"])
            s = shifts[int(answer)]
            s.telegram_chat_id = cid
            s.save(update_fields=["telegram_chat_id"])
        self.stdout.write("\nShifts and their groups:")
        for s in shifts.values():
            self.stdout.write(f"  {s}: {s.telegram_chat_id or '-- no group (its fires are not sent)'}")
        duty = on_duty(timezone.now())
        s = shifts.get(duty["smena"])
        if not s or not s.telegram_chat_id:
            self.stdout.write(self.style.WARNING(f"\nOn duty now: {duty['naziv']}, which has no group: no test sent."))
            return
        when = timezone.localtime().strftime("%d.%m.%Y %H:%M")
        telegram._to_chat(s, "sendMessage", text=(
            f"✅ Ботот на БППЗ Скопје е поставен ({when}).\n"
            f"Сега на должност е {s}, {duty['smena_vid']} смена: новите пожари на оваа смена ќе стигнуваат тука."))
        self.stdout.write(self.style.SUCCESS(f"\nTest message sent to {s}, on duty now ({duty['smena_vid']}). Done."))

    def _ask(self, prompt):
        try:
            return input(prompt).strip()
        except EOFError:
            return "q"

    def do_groups(self, smena, chat_id):
        chats = {}
        for u in telegram.call("getUpdates", allowed_updates=["message", "my_chat_member"]):
            for key in ("message", "my_chat_member"):
                chat = (u.get(key) or {}).get("chat")
                if chat and chat["type"] in ("group", "supergroup"):
                    chats[chat["id"]] = chat.get("title", "")
        if not chats:
            self.stdout.write("No groups yet. Add the bot to the squad's group, write /start in the group, "
                              "then run this again (Telegram keeps these for 24 hours).")
        for cid, title in chats.items():
            self.stdout.write(f"  {cid}   {title}")
        if chats:
            self.stdout.write("Then:  sudo bppz-telegram set <shift 1-4> <id>")

    def do_set(self, smena, chat_id):
        s = self._shift(smena)
        if chat_id is None:
            raise CommandError("Which group? sudo bppz-telegram set <shift> <id>   (ids: sudo bppz-telegram groups)")
        chat_id = chat_id.strip()
        if chat_id and not chat_id.lstrip("-").isdigit():
            raise CommandError("A group id is a number, usually starting with -100.")
        s.telegram_chat_id = chat_id
        s.save(update_fields=["telegram_chat_id"])
        self.stdout.write(self.style.SUCCESS(f"{s}: {chat_id or 'group cleared'}"))

    def do_test(self, smena, chat_id):
        s = self._shift(smena)
        if not s.telegram_chat_id:
            raise CommandError(f"{s} has no group yet: sudo bppz-telegram set {s.broj} <id>")
        now = timezone.localtime().strftime("%d.%m.%Y %H:%M")
        telegram._to_chat(s, "sendMessage", text=f"✅ Проба од системот на БППЗ Скопје ({now}): новите пожари на "
                                                 f"{s} ќе стигнуваат во оваа група.")
        self.stdout.write(self.style.SUCCESS(f"Test message sent to {s}'s group."))
