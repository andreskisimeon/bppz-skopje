from django.core.management.base import BaseCommand, CommandError

from p2.access_import import import_p2


class Command(BaseCommand):
    help = "Import P-2 sheets from an Access back end (.accdb). Existing year+number pairs are skipped."

    def add_arguments(self, parser):
        parser.add_argument("accdb")
        parser.add_argument("--documents-dir", help="Copy of the Access DokumentiRoot folder, to import the scans too")
        parser.add_argument("--dry-run", action="store_true", help="Check everything, then roll back")

    def handle(self, accdb, documents_dir, dry_run, **options):
        try:
            stats = import_p2(accdb, documents_dir=documents_dir, dry_run=dry_run, log=self.stdout.write)
        except Exception as exc:  # report the row problem clearly, nothing is saved
            raise CommandError(f"Import stopped, nothing saved: {exc}") from exc
        self.stdout.write(", ".join(f"{k}: {v}" for k, v in stats.items()))
        self.stdout.write(self.style.WARNING("Dry run: rolled back.") if dry_run else self.style.SUCCESS("Done."))
