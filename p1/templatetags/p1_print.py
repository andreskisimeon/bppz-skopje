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


@register.filter
def label_of(form, name):
    return form[name].label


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
