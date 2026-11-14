from django.core.management.base import BaseCommand, CommandError

from codebooks.importer import DEFAULT_DIR, compare_or_import


class Command(BaseCommand):
    help = "Import the 43 Access codebooks from CSV, or check that the database matches them (--check)."

    def add_arguments(self, parser):
        parser.add_argument("--dir", default=str(DEFAULT_DIR), help="Folder with lkp_*.csv files")
        parser.add_argument("--check", action="store_true", help="Only compare; exit with an error on any difference")
        parser.add_argument("--rename", action="store_true",
                            help="Also reset names to the Access CSV (by default only missing codes are added, so names "
                                 "edited in the admin panel are kept)")

    def handle(self, *args, dir, check, rename, **options):
        results = compare_or_import(dir, apply=not check, rename=rename)
        rows = 0
        differences = 0
        for r in results:
            rows += r.total
            line = f"{r.model.access_table:<28} {r.total:>3} codes"
            notes = []
            if r.added:
                notes.append(f"{'missing' if check else 'added'} {r.added}")
            if r.renamed:
                notes.append(f"{'renamed' if rename and not check else 'different name'} {[s for s, _, _ in r.renamed]}")
            if r.extra:
                notes.append(f"only in database {r.extra}")
            if notes:
                differences += 1
                line += "  " + "; ".join(notes)
            self.stdout.write(line)
        self.stdout.write(f"{len(results)} codebooks, {rows} codes.")
        if check:
            if differences:
                raise CommandError(f"{differences} codebook(s) differ from the Access CSV files.")
            self.stdout.write(self.style.SUCCESS("All codebooks match the Access codes."))
        else:
            self.stdout.write(self.style.SUCCESS("Import finished."))
