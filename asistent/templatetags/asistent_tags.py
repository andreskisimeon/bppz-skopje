"""The assistant's answer as HTML: paragraphs, "- " lists, tables and **bold**. Everything else stays plain text."""

import re

from django import template
from django.utils.html import escape
from django.utils.safestring import mark_safe

register = template.Library()

RULE = re.compile(r"^\|?\s*:?-{2,}:?\s*(\|\s*:?-{2,}:?\s*)*\|?$")
ITEM = re.compile(r"^\s*(?:[-*•]|\d{1,2}[.)])\s+")
NUMBER = re.compile(r"^[+\-−]?[\d.,\s]+%?$")


def _inline(text):
    return re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", escape(text))


def _cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def _table(lines):
    head = _cells(lines[0])
    rows = [(_cells(line) + [""] * len(head))[:len(head)] for line in lines[2:]]
    num = [bool(rows) and all(NUMBER.match(r[i].replace("*", "")) or not r[i] for r in rows) for i in range(len(head))]
    css = [' class="num"' if n else "" for n in num]
    out = "".join(f"<th{css[i]}>{_inline(h)}</th>" for i, h in enumerate(head))
    body = "".join("<tr>" + "".join(f"<td{css[i]}>{_inline(c)}</td>" for i, c in enumerate(r)) + "</tr>" for r in rows)
    return f'<div class="table-wrap my-3"><table class="table"><thead><tr>{out}</tr></thead><tbody>{body}</tbody></table></div>'


@register.filter
def odgovor(text):
    lines, out, i = text.replace("\r", "").split("\n"), [], 0
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1
        elif "|" in line and i + 1 < len(lines) and RULE.match(lines[i + 1].strip()):
            j = i + 2
            while j < len(lines) and "|" in lines[j]:
                j += 1
            out.append(_table(lines[i:j]))
            i = j
        elif ITEM.match(line):
            tag, items = ("ol" if line.strip()[0].isdigit() else "ul"), []
            while i < len(lines) and ITEM.match(lines[i]):
                items.append(f"<li>{_inline(ITEM.sub('', lines[i]))}</li>")
                i += 1
            out.append(f'<{tag} class="answer-{tag}">{"".join(items)}</{tag}>')
        else:
            part = []
            while i < len(lines) and lines[i].strip() and not ITEM.match(lines[i]) and not (
                    "|" in lines[i] and i + 1 < len(lines) and RULE.match(lines[i + 1].strip())):
                part.append(_inline(re.sub(r"^#+\s*", "", lines[i])))
                i += 1
            out.append(f"<p>{'<br>'.join(part)}</p>")
    return mark_safe("".join(out))
