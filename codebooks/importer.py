"""Load and compare the Access codebooks from analysis/codebooks/*.csv."""

import csv
from dataclasses import dataclass, field
from pathlib import Path

from django.conf import settings
from django.db import transaction

from audit.context import acting_as

from .models import CODEBOOK_MODELS

DEFAULT_DIR = Path(settings.BASE_DIR) / "analysis" / "codebooks"


@dataclass
class Result:
    model: type
    added: list = field(default_factory=list)
    renamed: list = field(default_factory=list)  # (sifra, old, new)
    extra: list = field(default_factory=list)  # codes in the DB but not in the CSV
    total: int = 0

    @property
    def matches(self):
        return not (self.added or self.renamed or self.extra)


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as fh:
        rows = {}
        for line_no, row in enumerate(csv.DictReader(fh), start=2):
            sifra = int(row["Sifra"])
            naziv = row["Naziv"].strip()
            if not naziv:
                raise ValueError(f"{path.name}:{line_no}: empty Naziv")
            if sifra in rows:
                raise ValueError(f"{path.name}:{line_no}: duplicate Sifra {sifra}")
            rows[sifra] = naziv
        return rows


def compare_or_import(directory=DEFAULT_DIR, apply=False, rename=True):
    """
    Compare every codebook with its CSV. With apply=True, add missing codes and
    fix changed names. Codes that exist only in the database are reported, never
    deleted (they may already be used on sheets).
    """
    directory = Path(directory)
    results = []
    with transaction.atomic(), acting_as("увоз на шифри"):
        for model in CODEBOOK_MODELS:
            path = directory / f"{model.access_table}.csv"
            if not path.exists():
                raise FileNotFoundError(f"Missing codebook file {path}")
            wanted = read_csv(path)
            existing = {o.sifra: o for o in model.objects.all()}
            res = Result(model=model, total=len(wanted))
            for sifra, naziv in wanted.items():
                obj = existing.get(sifra)
                if obj is None:
                    res.added.append(sifra)
                    if apply:
                        model.objects.create(sifra=sifra, naziv=naziv)
                elif obj.naziv != naziv:
                    res.renamed.append((sifra, obj.naziv, naziv))
                    # rename=False keeps names edited in the admin panel (container start must not undo them).
                    if apply and rename:
                        obj.naziv = naziv
                        obj.save()
            res.extra = sorted(set(existing) - set(wanted))
            results.append(res)
    return results
