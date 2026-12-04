import sys
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.utils import timezone

from smeni.staff_import import StaffImportError, import_staff


class Command(BaseCommand):
    help = "Import the staff list from Excel (.xls / .xlsx). '-' reads the file from standard input."

    def add_arguments(self, parser):
        parser.add_argument("file")
        parser.add_argument("--od", type=date.fromisoformat, help="Changed shifts count from this date (YYYY-MM-DD); default today")
        parser.add_argument("--dry-run", action="store_true", help="Check everything and print the summary, save nothing")

    def handle(self, file, od, dry_run, **options):
        content = sys.stdin.buffer.read() if file == "-" else open(file, "rb").read()
        try:
            stats = import_staff(content, od or timezone.localdate(), dry_run=dry_run, log=self.stdout.write)
        except StaffImportError as exc:
            raise CommandError(f"Ништо не е зачувано. Поправете ги редовите во датотеката:\n{exc}") from exc
        for k, v in stats.items():
            self.stdout.write(f"  {k}: {v}")
        self.stdout.write(self.style.WARNING("Проба (--dry-run): ништо не е зачувано.") if dry_run
                          else self.style.SUCCESS("Зачувано."))
