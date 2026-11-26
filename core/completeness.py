"""
"Everything that applies must be filled" for the P-1 / P-2 sheets (brigade decision, 14.11.2026):
a sheet is not saved while a required field is empty. Numbers count as filled when 0 is entered.

Rules are declared per sheet (p1/completeness.py, p2/completeness.py) with:
  req("field")                              the field must be filled
  one_of("label", ["a", "b"], filled=...)   at least one of the fields (alternatives on the paper form)
  when(condition, rule, ...)                the rules apply only when condition(data) is true
`data` is the form's cleaned_data. check() returns the missing rules; mark() puts the errors on the form.
"""

from dataclasses import dataclass, field


def is_filled(value):
    if value is None:
        return False
    if isinstance(value, str):
        return value.strip() != ""
    if hasattr(value, "exists") and hasattr(value, "count"):  # many-to-many queryset
        return value.exists()
    return True


def yes(name):
    """Condition: a Да / Не codebook field answered "Да" (code 1)."""
    return lambda data: getattr(data.get(name), "sifra", None) == 1


@dataclass
class Rule:
    fields: list
    label: str = ""                       # set for groups; single fields use the form label
    filled: object = None                 # custom "is filled" test for groups
    conditions: list = field(default_factory=list)

    def applies(self, data):
        return all(c(data) for c in self.conditions)

    def missing(self, data):
        if not self.applies(data):
            return False
        if self.filled is not None:
            return not self.filled(data)
        return not any(is_filled(data.get(f)) for f in self.fields)


def req(*names):
    return [Rule([n]) for n in names]


def one_of(label, names, filled=None):
    return [Rule(list(names), label=label, filled=filled)]


def when(condition, *rule_lists):
    out = []
    for rules in rule_lists:
        for r in rules:
            out.append(Rule(r.fields, r.label, r.filled, r.conditions + [condition]))
    return out


def flatten(*rule_lists):
    return [r for rules in rule_lists for r in rules]


def optional_fields(form, rules, also_required=()):
    """Form fields no rule ever asks for: shown with "(не е задолжително)" next to the label."""
    ruled = {f for r in rules for f in r.fields} | set(also_required) | {"reden_broj", "godina", "loaded_version"}
    return {name for name in form.fields if name not in ruled}


def check(rules, data):
    return [r for r in rules if r.missing(data)]


def mark(form, rules, tab_of_field):
    """Add an error to every empty required field; return [(label, tab)] for the summary on the page."""
    data = getattr(form, "cleaned_data", {})
    summary = []
    for rule in check(rules, data):
        names = [n for n in rule.fields if n in form.fields]
        if not names:
            continue
        if len(names) == 1 and not rule.label:
            message = "Пополнете го ова поле."
            label = form.fields[names[0]].label
        else:
            label = rule.label
            message = f"Пополнете барем едно од: {rule.label}."
        for n in names:
            if n not in form.errors:
                form.add_error(n, message)
        summary.append((label, tab_of_field.get(names[0], "t1")))
    return summary


def grid_has_values(formset, columns=None):
    """True when at least one row of a fixed-row table has a number entered."""
    for f in formset.forms:
        data = getattr(f, "cleaned_data", None) or {}
        cols = columns or [c for c in f.fields if c not in ("id", "DELETE") and not f.fields[c].disabled
                           and not getattr(f.fields[c].widget, "is_hidden", False)]
        if any(data.get(c) is not None and data.get(c) != "" for c in cols):
            return True
    return False


def missing_tabs(rules, values, tab_of_field):
    """Tabs with an empty required field, for a saved sheet (values: field name -> stored value)."""
    return {tab_of_field.get(r.fields[0], "t1") for r in check(rules, values)}


def instance_values(instance, names):
    return {n: getattr(instance, n, None) for n in names}
