from collections import defaultdict

from django.apps import apps
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand

PROJECT_APPS = {"accounts", "audit", "codebooks", "core", "dokumenti", "p1", "p2", "statistika", "smeni", "aktivni",
                "vozila", "asistent"}


class Command(BaseCommand):
    help = ("Read-only check of every record against the models' own rules (fields, choices, constraints, uniqueness) "
            "and of the shift history. Prints table, field, error code and record ids only, never values "
            "(they can be personal data). Exit code 1 when something is wrong.")

    def handle(self, **options):
        problems = 0
        for model in apps.get_models():
            if model._meta.app_label not in PROJECT_APPS or not model._meta.managed:
                continue
            bad = defaultdict(list)  # (field, code) -> ids
            n = 0
            for obj in model._default_manager.all().iterator(chunk_size=500):
                n += 1
                try:
                    obj.full_clean()
                except ValidationError as exc:
                    for field, errors in exc.error_dict.items():
                        for e in errors:
                            bad[(field, e.code or "invalid")].append(obj.pk)
            for (field, code), ids in sorted(bad.items()):
                problems += len(ids)
                shown = ", ".join(str(i) for i in ids[:20]) + (" ..." if len(ids) > 20 else "")
                self.stdout.write(f"{model._meta.label}.{field}: {code} x{len(ids)}  ids: {shown}")
            self.stdout.write(f"  {model._meta.label}: {n} records checked")
        problems += self.shift_history()
        if problems:
            self.stdout.write(self.style.ERROR(f"{problems} problem(s) found."))
            raise SystemExit(1)
        self.stdout.write(self.style.SUCCESS("No problems found."))

    def shift_history(self):
        """The current shift must equal the latest dated shift (smeni.days.set_shift keeps them in step)."""
        from smeni.models import Vraboten, VoSmena

        latest = {}
        for vid, smena in VoSmena.objects.order_by("vraboten_id", "od").values_list("vraboten_id", "smena_id"):
            latest[vid] = smena
        wrong = [v.pk for v in Vraboten.objects.filter(pk__in=latest) if v.smena_id != latest[v.pk]]
        if wrong:
            self.stdout.write(f"smeni.Vraboten.smena: differs from the latest dated shift x{len(wrong)}  ids: {wrong[:20]}")
        self.stdout.write(f"  shift history: {len(latest)} employees with dated changes checked")
        return len(wrong)
