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
