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


@register.filter
def next_tab(tabs, key):
    """(key, title) of the tab after `key`, or None for the last one."""
    keys = [t[0] for t in tabs]
    i = keys.index(key) if key in keys else -1
    return (tabs[i + 1][0], tabs[i + 1][1]) if 0 <= i < len(keys) - 1 else None
