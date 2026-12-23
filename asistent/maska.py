"""
Names of the staff never go to the AI service. Before sending, a name typed in a question becomes a code ([V12], the
employee's record number); in the answer the code becomes the name again, but only for people this user may see.
"""

import re

from django.db.models import Q

from smeni.models import Vraboten, visible_shifts

CODE = re.compile(r"\[\s*[VВ]\s*(\d{1,9})\s*\]")  # also with a Cyrillic В
BARE = re.compile(r"(?<![\w\[])[VВ](\d{1,9})(?!\w)")  # the small model leaves the brackets out
LONG_NUMBER = re.compile(r"(?<!\d)(?:\d[ /-]?){8,}\d(?!\d)")  # phone, personal number (ЕМБГ), bank account
MANY = 12


def visible_staff(user):
    if not user.has_perm("smeni.view_vraboten"):
        return Vraboten.objects.none()
    q = Q(smena_id__in=visible_shifts(user))
    if user.has_perm("smeni.view_site_smeni"):
        q |= Q(smena__isnull=True)
    return Vraboten.objects.filter(q)


def _word(text):
    return r"\s+".join(re.escape(w) for w in text.split())


def hide(text, user):
    """The question as it is sent."""
    allowed = set(visible_staff(user).values_list("pk", flat=True))
    full, family = {}, {}
    for pk, first, last in Vraboten.objects.values_list("pk", "ime", "prezime"):
        first, last = " ".join(first.split()), " ".join(last.split())
        if first and last:
            for name in (f"{first} {last}", f"{last} {first}"):
                full.setdefault(name.casefold(), set()).add(pk)
        if len(last) >= 4:
            family.setdefault(last, set()).add(pk)

    def code(pks):
        known = sorted(pks & allowed)
        if not known:
            return "[вработен што корисникот не го гледа]"
        return " или ".join(f"[V{pk}]" for pk in known[:MANY]) + (" или други" if len(known) > MANY else "")

    folded = text.casefold()
    for name in sorted(full, key=len, reverse=True):
        if name.split()[0] in folded:  # quick check before the exact one
            text = re.sub(rf"(?<!\w){_word(name)}(?!\w)", lambda m, n=name: code(full[n]), text, flags=re.IGNORECASE)
    for name in sorted(family, key=len, reverse=True):
        if name in text:  # a family name alone: as written, so ordinary words are left alone
            text = re.sub(rf"(?<!\w){_word(name)}(?!\w)", lambda m, n=name: code(family[n]), text)
    return LONG_NUMBER.sub("[број]", text)


def show(text, user):
    """The answer as this user reads it."""
    wanted = {int(n) for n in CODE.findall(text) + BARE.findall(text)}
    names = {v.pk: f"{v.prezime} {v.ime}" for v in visible_staff(user).filter(pk__in=wanted)} if wanted else {}
    text = BARE.sub(lambda m: names.get(int(m[1]), m[0]), text)  # not a known code: it may be something else, left as it is
    return CODE.sub(lambda m: names.get(int(m[1]), "(вработен)"), text)
