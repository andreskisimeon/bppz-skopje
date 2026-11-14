from django import template

register = template.Library()


@register.filter
def by_tab(missing, tabs):
    """[(label, tab)] -> [(tab key, tab title, [labels])] in the order of the form's tabs."""
    titles = [(t[0], t[1]) for t in tabs]
    groups = {}
    for label, tab in missing:
        groups.setdefault(tab, []).append(label)
    return [(key, title, groups[key]) for key, title in titles if key in groups]
