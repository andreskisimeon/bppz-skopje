from django import template

register = template.Library()


@register.filter
def casmin(delta):
    """A length of time as hours:minutes, 3:25; hours go past 24 (a month's total)."""
    if delta is None:
        return "—"
    minutes = int(delta.total_seconds() // 60)
    return f"{minutes // 60}:{minutes % 60:02d}"
