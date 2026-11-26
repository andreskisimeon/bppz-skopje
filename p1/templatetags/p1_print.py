import re
from decimal import Decimal

from django import template
from django.utils.formats import number_format

register = template.Library()


@register.filter
def kod(obj):
    """Code for the box on the right side of the paper form."""
    return f"{obj.sifra:02d}" if obj is not None else ""


@register.filter
def naziv(obj):
    return obj.naziv if obj is not None else "—"


@register.filter
def broj(value, decimals=0):
    """Number with thousands separator, no trailing zeros; dash when empty."""
    if value is None or value == "":
        return "—"
    if isinstance(value, Decimal) and value == value.to_integral():
        value = int(value)
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    return number_format(value, decimal_pos=None if isinstance(value, int) else int(decimals or 2), force_grouping=True)


@register.filter
def bound(form, name):
    return form[name]


@register.filter
def errors_of(form, name):
    return form[name].errors



ZEMJ = ["drz_pov", "drz_kol", "priv_pov", "priv_kol", "drug_pov", "drug_kol"]
SUMA = ["g1_drz", "g1_priv", "g2_drz", "g2_priv", "g3_drz", "g3_priv"]


@register.filter
def zemj_values(row):
    return [getattr(row, n) for n in ZEMJ]


@register.filter
def suma_values(row):
    return [getattr(row, n) for n in SUMA]


@register.filter
def grid_totals(block):
    return [block["totals"].get(n, 0) for n in block["grid"].values]


@register.filter
def suma_totals(totals):
    return [totals.get(n, 0) for n in SUMA]


@register.filter
def index(seq, i):
    try:
        return seq[i]
    except (IndexError, TypeError, KeyError):
        return None


_SECTION = re.compile(r"^((?:[IVX]+\.?|\d+(?:\.\d+)*\.?)(?:\s*[–-]\s*\d+(?:\.\d+)*\.?)?)\s*(.*)$")


@register.filter
def section_parts(heading):
    """'1. Место на пожарот' -> ('1', 'Место на пожарот'); 'Потпис' -> ('', 'Потпис')."""
    m = _SECTION.match(str(heading))
    if not m:
        return ("", heading)
    number = re.sub(r"\s*[–-]\s*", "–", m.group(1)).rstrip(".")
    return (number, m.group(2) or heading)


@register.filter
def code_parts(label):
    """'08 Центар' -> ('08', 'Центар'); labels without a leading code -> ('', label)."""
    text = str(label)
    head, _, rest = text.partition(" ")
    if head.isdigit() and rest:
        return (head, rest)
    return ("", text)


@register.filter
def strip_dot(value):
    return str(value).rstrip(".")


# ---------------------------------------------------------------- paper-form print layout

@register.simple_tag
def options(sheet, field):
    """Every choice printed on the paper form for a coded field: [(code, name, selected)], in code order."""
    model = sheet._meta.get_field(field).related_model
    current = getattr(sheet, f"{field}_id", None)
    rows = model.objects.order_by("sifra")
    if hasattr(model, "aktiven"):
        from django.db.models import Q

        rows = rows.filter(Q(aktiven=True) | Q(pk=current))
    return [(r.sifra, r.naziv, r.sifra == current) for r in rows]


@register.filter
def boxes(value, cells=2):
    """The value written into the paper form's code boxes (└┴┘), right-aligned, one character per cell."""
    from django.utils.html import format_html, format_html_join, mark_safe

    cells = int(cells)
    text = "" if value is None or value == "" else str(getattr(value, "sifra", value))
    if getattr(value, "sifra", None) is not None and cells >= 2:
        text = f"{value.sifra:02d}"
    full = text.strip()
    text = text[-cells:].rjust(cells)
    inner = format_html_join("", '<i aria-hidden="true">{}</i>', ((c.strip() or "\u00a0",) for c in text))
    # The whole value once more, hidden: screen readers read "15,5", not five separate boxes.
    label = format_html('<span class="sr">{}</span>', full) if full else ""
    return mark_safe(f'<span class="cb">{label}{inner}</span>')


@register.filter
def dt(value, part):
    """One part of a date-time for the paper form's separate blanks: d, m, Y, H or i."""
    from django.utils import timezone

    if value is None:
        return ""
    if hasattr(value, "hour") and timezone.is_aware(value):
        value = timezone.localtime(value)
    return value.strftime({"d": "%d", "m": "%m", "Y": "%Y", "H": "%H", "i": "%M", "date": "%d.%m.%Y"}[part])


@register.filter
def name_unit(naziv):
    """'Сено (тони)' -> ('Сено', 'тони'); without a unit -> (naziv, '')."""
    m = re.match(r"^(.*?)\s*\(([^()]*)\)\s*$", str(naziv))
    return (m.group(1), m.group(2)) if m else (str(naziv), "")


@register.filter
def code2(sifra):
    return f"{sifra:02d}"


@register.filter
def in_pairs(rows):
    """Two columns read top to bottom, as on the paper: [(1, 3), (2, 4)]."""
    half = (len(rows) + 1) // 2
    return [(rows[i], rows[i + half] if i + half < len(rows) else None) for i in range(half)]


@register.filter
def plain(value):
    """A number as written into the paper boxes: no thousands separator, decimal comma, no trailing zeros."""
    if value is None or value == "":
        return ""
    if isinstance(value, Decimal):
        value = value.normalize()
        text = format(value, "f")
    else:
        text = str(value)
    return text.replace(".", ",")
