"""Columns of the full P-1 Excel: every field of the sheet, in the order of the paper form."""

from codebooks.models import Codebook

from .forms import FORM_FIELDS
from .models import Pozar

EXTRA = ["Документи (број)", "За статистиката недостасува", "Внесено на", "Внесено од"]


def _fields():
    return [Pozar._meta.get_field(n) for n in FORM_FIELDS if not Pozar._meta.get_field(n).many_to_many]


def sheet_columns():
    return [str(f.verbose_name)[:1].upper() + str(f.verbose_name)[1:] for f in _fields()] + EXTRA


def sheet_row(s):
    row = []
    for f in _fields():
        value = getattr(s, f.name)
        if f.is_relation and isinstance(value, Codebook):
            value = value.naziv
        row.append(value)
    row += [getattr(s, "n_dok", None), ", ".join(label for label, _ in s.missing_for_stats()),
            s.created_at, str(s.created_by) if s.created_by_id else ""]
    return row
