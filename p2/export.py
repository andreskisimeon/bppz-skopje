"""Columns of the full P-2 Excel: the sheet fields in paper order, then one tab per paper table."""

from codebooks.models import Codebook

from .layout import FORM_FIELDS
from .models import Pozar2

EXTRA = ["Опожарено вкупно (ha)", "Загуби вкупно (x 1.000 ден)", "Документи (број)",
         "За статистиката недостасува", "Внесено на", "Внесено од"]


def _fields():
    return [Pozar2._meta.get_field(n) for n in FORM_FIELDS]


def _label(text):
    text = str(text)
    return text[:1].upper() + text[1:]


def sheet_columns():
    return [_label(f.verbose_name) for f in _fields()] + EXTRA


def sheet_row(s):
    row = []
    for f in _fields():
        value = getattr(s, f.name)
        if f.is_relation and isinstance(value, Codebook):
            value = value.naziv
        row.append(value)
    row += [s.ha, s.zaguba, s.n_dok, ", ".join(label for label, _ in s.missing_for_stats()),
            s.created_at, str(s.created_by) if s.created_by_id else ""]
    return row


def grid_tab(grid, ids, key):
    """One paper table (7.1 ... 10.2.4) as rows: year, number, row keys, values."""
    headers = ["Година", "Реден број"] + [_label(h) for h in grid.key_headers] + [_label(h) for h in grid.headers]
    rows = []
    qs = (grid.model.objects.filter(pozar2_id__in=ids).select_related(*grid.keys)
          .order_by("pozar2__godina", "pozar2__reden_broj", *grid.keys))
    for r in qs:
        rows.append([*key[r.pozar2_id], *[getattr(r, k).naziv for k in grid.keys], *[getattr(r, v) for v in grid.values]])
    return (grid.title.split(" (")[0][:31], headers, rows)
