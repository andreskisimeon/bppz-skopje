"""Staff list from HR (Excel .xls or .xlsx) into Vraboten.

Columns are found by their heading (first row that has "Име" and "Презиме"); only Име and Презиме are required.
People are matched by службен број when the file has it, else by name + surname. A changed shift is recorded from
`od` (dated shift history), so past months keep the old shift. Employees missing from the file are only reported.

Religion: the вероисповед column; when empty, a note in the community column ("Албанец (православен)",
"Македонец - муслиман"); else by community (brigade decision 2026-12-04). Everything can be corrected in the form.
"""

import io
import re
from collections import Counter

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Vraboten

COLUMNS = {
    "sluzben_broj": ("службен број", "сл. број", "сл.број", "евиденциски број"),  # not "број": often a row number
    "ime": ("име",),
    "prezime": ("презиме",),
    "smena": ("смена",),
    "rabotno_mesto": ("работно место", "звање", "функција"),
    "stanica": ("станица", "противпожарна станица"),
    "telefon": ("телефон", "тел", "мобилен"),
    "nacionalnost": ("заедница", "националност"),
    "veroispoved": ("вероисповед", "религија"),
}
COMMUNITY = [("македон", "Македонец"), ("албан", "Албанец"), ("турч", "Турчин"), ("турц", "Турчин"), ("ром", "Ром"),
             ("срб", "Србин"), ("влав", "Влав"), ("влаш", "Влав"), ("бошњ", "Бошњак")]
RELIGION_WORDS = [("правосл", "Православна"), ("муслим", "Исламска"), ("ислам", "Исламска"), ("католи", "Католичка")]
RELIGION_BY_COMMUNITY = {"Македонец": "Православна", "Србин": "Православна", "Влав": "Православна", "Ром": "Православна",
                         "Албанец": "Исламска", "Турчин": "Исламска", "Бошњак": "Исламска"}
ROMAN = {"I": 1, "II": 2, "III": 3, "IV": 4}


class StaffImportError(ValueError):
    pass


def _norm(text):
    return re.sub(r"\s+", " ", str(text)).strip().rstrip(":.").lower()


def _text(value):
    """Cell value as text; whole numbers from Excel (12.0) without the .0."""
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return re.sub(r"\s+", " ", str(value if value is not None else "")).strip()


def read_rows(content):
    """All rows of the first sheet as lists of cell values. content: bytes of .xlsx (zip) or .xls."""
    if content[:2] == b"PK":
        from openpyxl import load_workbook

        ws = load_workbook(io.BytesIO(content), read_only=True, data_only=True).worksheets[0]
        return [list(r) for r in ws.iter_rows(values_only=True)]
    import xlrd

    sh = xlrd.open_workbook(file_contents=content).sheet_by_index(0)
    return [sh.row_values(r) for r in range(sh.nrows)]


def find_columns(rows):
    """(index of the heading row, {field: column index})."""
    for i, row in enumerate(rows[:15]):
        heads = [_norm(c) for c in row]
        cols = {}
        for field, names in COLUMNS.items():
            for j, h in enumerate(heads):
                if h in names and j not in cols.values():
                    cols[field] = j
                    break
        if "ime" in cols and "prezime" in cols:
            return i, cols
    raise StaffImportError("Не е најден ред со наслови „Име“ и „Презиме“ во првите 15 редови.")


def community_of(text):
    t = text.lower()
    return next((name for prefix, name in COMMUNITY if t.startswith(prefix)), "Друга")


def religion_of(religion_text, community_text, community):
    for text in (religion_text, community_text):
        t = text.lower()
        found = next((name for word, name in RELIGION_WORDS if word in t), None)
        if found:
            return found
    if religion_text:
        return "Друга"
    return RELIGION_BY_COMMUNITY.get(community, "Друга")


def shift_of(text):
    t = text.upper().replace("СМЕНА", "").strip()
    if not t:
        return None
    n = ROMAN.get(t) or (int(t) if t.isdigit() else None)
    if n not in (1, 2, 3, 4):
        raise ValueError(f"непозната смена „{text}“")
    return n


def parse(content):
    """[(row number, {field: value})] for every person in the file, and [(row number, error)]."""
    rows = read_rows(content)
    head, cols = find_columns(rows)
    people, errors = [], []
    for n, row in enumerate(rows[head + 1:], start=head + 2):
        cell = {f: _text(row[j]) if j < len(row) else "" for f, j in cols.items()}
        if not cell["ime"] and not cell["prezime"]:
            continue  # empty or a total line
        if not cell["ime"] or not cell["prezime"]:
            errors.append((n, "недостига име или презиме"))
            continue
        try:
            p = {"ime": cell["ime"], "prezime": cell["prezime"]}
            if "smena" in cols:  # no shift column = keep everyone's shift
                p["smena"] = shift_of(cell["smena"])
        except ValueError as exc:
            errors.append((n, str(exc)))
            continue
        for f in ("sluzben_broj", "rabotno_mesto", "stanica", "telefon"):
            if cell.get(f):
                p[f] = cell[f]
        if "nacionalnost" in cols or "veroispoved" in cols:
            community = community_of(cell.get("nacionalnost", ""))
            p["nacionalnost"] = community
            p["veroispoved"] = religion_of(cell.get("veroispoved", ""), cell.get("nacionalnost", ""), community)
        people.append((n, p))
    return people, errors


def _fits(employee, n, errors):
    """False (and an error for row n) when a value is not accepted, e.g. a text longer than the field."""
    try:
        employee.clean_fields(exclude=["smena"])
    except ValidationError as exc:
        errors += [(n, f"{Vraboten._meta.get_field(f).verbose_name}: {' '.join(msgs)}") for f, msgs in exc.message_dict.items()]
        return False
    return True


@transaction.atomic
def import_staff(content, od, dry_run=False, log=lambda *a: None):
    """Create or update the employees of the file. Returns counts; raises StaffImportError (nothing saved) on any error."""
    from .days import set_shift

    people, errors = parse(content)
    names = Counter((p["ime"].lower(), p["prezime"].lower()) for _, p in people)
    errors += [(n, "ист човек (име и презиме) двапати во датотеката") for n, p in people
               if names[(p["ime"].lower(), p["prezime"].lower())] > 1 and not p.get("sluzben_broj")]
    by_badge = {v.sluzben_broj: v for v in Vraboten.objects.exclude(sluzben_broj=None)}
    by_name = {}
    for v in Vraboten.objects.all():
        by_name.setdefault((v.ime.lower(), v.prezime.lower()), []).append(v)
    stats = Counter()
    seen = set()
    order = Counter()
    for n, p in people:
        v = by_badge.get(p.get("sluzben_broj"))
        if v is None:
            same = by_name.get((p["ime"].lower(), p["prezime"].lower()), [])
            if p.get("sluzben_broj"):  # a row with a badge never takes over someone who has another badge
                same = [x for x in same if not x.sluzben_broj]
            if len(same) > 1:
                errors.append((n, "има повеќе вработени со исто име и презиме: внесете службен број"))
                continue
            v = same[0] if same else None
        if v is not None and v.pk in seen:
            errors.append((n, "истиот вработен е веќе во друг ред од датотеката"))
            continue
        new_shift = p.pop("smena") if "smena" in p else (v.smena_id if v else None)
        order[new_shift] += 1
        p["redosled"] = order[new_shift]
        if v is None:
            v = Vraboten(smena_id=new_shift, **p)
            if not _fits(v, n, errors):
                continue
            v.save()
            stats["нови"] += 1
        else:
            changed = [f for f, val in p.items() if getattr(v, f) != val] + ([] if v.aktiven else ["aktiven"])
            for f, val in p.items():
                setattr(v, f, val)
            v.aktiven = True
            if not _fits(v, n, errors):
                continue
            if changed:
                v.save()
                stats["изменети"] += 1
            if v.smena_id != new_shift:
                set_shift(v, new_shift, od)
                stats["променета смена"] += 1
            if not changed and v.smena_id == new_shift:
                stats["без промена"] += 1
        seen.add(v.pk)
        if v.sluzben_broj:  # the same badge again further down in the file is an error, not a database crash
            by_badge[v.sluzben_broj] = v
        stats[f"смена {new_shift}" if new_shift else "без смена"] += 1
    if errors:
        raise StaffImportError("\n".join(f"ред {n}: {e}" for n, e in sorted(errors)))
    missing = Vraboten.objects.filter(aktiven=True).exclude(pk__in=seen)
    stats["активни во системот, ги нема во датотеката"] = missing.count()
    for v in missing[:20]:
        log(f"  нема во датотеката: {v}")
    if dry_run:
        transaction.set_rollback(True)
    return dict(stats)
