"""
Find a typed address on the map of Skopje, on this PC: no outside service. The list (aktivni/map/adresi.json) is
made from the map file by deploy/build_addresses.py: streets, the house numbers OpenStreetMap has, villages,
neighbourhoods and named spots.

search("Партизански одреди 15") -> [{"label", "sub", "lat", "lng", "exact"}, ...], best first.
Latin letters are read as Macedonian ("partizanski odredi"), also without their marks ("Cupovski" = "Чуповски");
"ул." / "бул." / "бр." / "с." are ignored, and so are "бб", "влез 2", "стан 4". The house number may be followed by
more ("Македонија 11, Центар").
"""

import json
import re
from pathlib import Path

FILE = Path(__file__).resolve().parent / "map" / "adresi.json"
_data = {}

LATIN = [("dzh", "џ"), ("dž", "џ"), ("gj", "ѓ"), ("kj", "ќ"), ("zh", "ж"), ("ch", "ч"), ("sh", "ш"), ("lj", "љ"),
         ("nj", "њ"), ("dz", "ѕ"), ("ž", "ж"), ("č", "ч"), ("ć", "ќ"), ("š", "ш"), ("đ", "ѓ"), ("a", "а"), ("b", "б"),
         ("c", "ц"), ("d", "д"), ("e", "е"), ("f", "ф"), ("g", "г"), ("h", "х"), ("i", "и"), ("j", "ј"), ("k", "к"),
         ("l", "л"), ("m", "м"), ("n", "н"), ("o", "о"), ("p", "п"), ("q", "к"), ("r", "р"), ("s", "с"), ("t", "т"),
         ("u", "у"), ("v", "в"), ("w", "в"), ("x", "кс"), ("y", "ј"), ("z", "з")]
OTHER = str.maketrans({"ћ": "ќ", "ђ": "ѓ", "й": "ј", "ы": "и", "ё": "е", "э": "е"})
SKIP = {"ул", "улица", "бул", "булевар", "бр", "број", "с", "село", "нас", "населба", "н", "во", "кај", "на", "до",
        "скопје", "бб"}
STREET_WORDS = {"ул", "улица", "бул", "булевар"}  # typed: a short name ("Улица 4") is meant
INSIDE = {"влез", "стан", "кат", "ламела"}  # inside the building: this word and what follows it are left out
NUMBER = re.compile(r"^\d+[а-ш]?(/\d+[а-ш]?)*$")
FOLD = str.maketrans("чќшжџѕѓљњ", "ццсзззглн")  # what is typed as c, s, z, g, l, n on a keyboard without the marks
NO_NUMBERS = 10 ** 9
CENTRE = (41.9965, 21.4314)
# What a named spot is, said in Macedonian next to it in the list.
KINDS = {"locality": "место", "village": "село", "hamlet": "село", "town": "град", "city": "град",
         "neighbourhood": "населба", "suburb": "населба", "macrohood": "населба", "school": "училиште",
         "hospital": "болница", "clinic": "амбуланта", "bus_stop": "постојка", "fuel": "бензинска",
         "supermarket": "маркет", "place_of_worship": "храм", "university": "факултет", "kindergarten": "градинка",
         "pharmacy": "аптека", "marketplace": "пазар", "mall": "трговски центар", "stadium": "стадион",
         "park": "парк", "police": "полиција", "fire_station": "противпожарна", "peak": "врв",
         "administrative": "општина"}
AREA_KINDS = {"locality", "village", "hamlet", "town", "city", "neighbourhood", "suburb", "macrohood"}


def norm(text):
    text = re.sub(r"(?<=\d)\s*-\s*(?=\d)", "/", text)  # "18-1", "1 - 3": one house number, written as "18/1"
    text = text.lower().translate(OTHER)
    for a, b in LATIN:
        text = text.replace(a, b)
    return re.sub(r"[^\w/]+", " ", text).split()


def _fold(words):
    return [w.translate(FOLD).replace("дз", "з").replace("дј", "г") for w in words]


def _words(name):
    return [w for w in norm(name) if w not in SKIP] or norm(name)


def _load():
    if "streets" not in _data:
        try:
            raw = json.loads(FILE.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raw = {"streets": [], "places": []}
        entries = []
        for name, latin, area, point, nums in raw["streets"]:
            nums = {"".join(norm(k)): p for k, p in nums.items()}  # "113A" as typed: "113а"
            entries.append({"label": name, "sub": area, "point": point, "nums": nums, "street": True,
                            "words": _words(name), "extra": _fold(norm(area) + norm(latin)), "rank": 0})
        for name, latin, kind, area, point in raw["places"]:
            what = KINDS.get(kind, "")
            entries.append({"label": name, "sub": ", ".join(x for x in (what, area) if x), "point": point, "nums": {},
                            "street": False, "words": _words(name), "extra": _fold(norm(area) + norm(latin)),
                            "rank": 0 if kind in AREA_KINDS else (2 if kind == "bus_stop" else 1)})
        for e in entries:
            e["fold"] = _fold(e["words"])
        _data["streets"] = entries
    return _data["streets"]


def _word_score(q, words):
    """3 a whole word, 2 the start of a word, 1 nearly the start (a different ending, 'Партизански'/'Партизанска')."""
    best = 0
    for w in words:
        if w == q:
            return 3
        if w.startswith(q):
            best = 2
        elif best < 1 and len(q) >= 5 and len(w) >= 5 and w[:len(q) - 2] == q[:len(q) - 2]:
            best = 1
    return best


def _number_point(nums, number):
    """(the house's point, how far off its number is): 0 the house itself, else the nearest number the map has on
    that street, preferring the same side (odd/even) unless the other side is more than 10 numbers nearer."""
    if number in nums:
        return nums[number], 0
    n = int(re.match(r"\d+", number).group())
    known = [(int(m.group()), k) for k in nums if (m := re.match(r"\d+", k))]
    if not known:
        return None, NO_NUMBERS
    off, key = min((abs(k - n) + (10 if k % 2 != n % 2 else 0), name) for k, name in known)
    return nums[key], max(off, 1)


def _tokens(query):
    """The typed words without what does not help ("ул.", "бб", "стан 4"), with "15 а" as one number "15а"."""
    words, out = norm(query), []
    for i, w in enumerate(words):
        if w in INSIDE and out:
            break
        if (len(w) == 1 and w.isalpha() and w not in "ис" and out and out[-1].isdigit() and i > 1
                and words[i - 1] == out[-1]):
            out[-1] += w
        elif w == "б" and words[i - 1:i] == ["б"] or w == "б" and words[i + 1:i + 2] == ["б"]:
            continue  # "б.б."
        elif w not in SKIP:
            out.append(w)
    return out, bool(STREET_WORDS & set(words))


def _matches(tokens, number, short_ok):
    """[(score, how far off the house number is, its point, entry)] of the entries that have every word typed."""
    if not tokens or sum(len(t) for t in tokens) < (1 if short_ok else 3):
        return []
    found, folded = [], _fold(tokens)
    for e in _load():
        score = 0
        for t, f in zip(tokens, folded):
            s = _word_score(f, e["fold"]) or (_word_score(f, e["extra"]) and 1)
            if not s:
                break
            score += s + (0.05 if t in e["words"] else 0)  # letter for letter, before the same without marks
        else:
            if e["fold"] and e["fold"][0].startswith(folded[0]):
                score += 1
            score -= len(e["words"]) * 0.1 + e["rank"]  # shorter names and streets first
            point, off = None, 0
            if number:
                point, off = _number_point(e["nums"], number) if e["street"] else (None, NO_NUMBERS)
            found.append((round(score, 2), off, point or e["point"], e))
    # Of streets with the same name: the one that has the house (or the nearest number), then the most central one.
    found.sort(key=lambda t: (-t[0], t[1], abs(t[2][0] - CENTRE[0]) + abs(t[2][1] - CENTRE[1])))
    return found


def search(query, limit=6):
    tokens, short_ok = _tokens(query)
    number, found = None, []
    if len(tokens) > 1 and NUMBER.match(tokens[-1]):  # "Македонија 11"
        number = tokens[-1]
        found = _matches(tokens[:-1], number, short_ok)
    if not found:
        number, found = None, _matches(tokens, None, short_ok)  # "11 Октомври", "Кеј 13 Ноември"
    at = next((i for i in range(len(tokens) - 1, 0, -1) if NUMBER.match(tokens[i])), None)
    if not found and at:  # "Македонија 11, Центар"; what follows the number may be anything
        number = tokens[at]
        found = (_matches(tokens[:at] + tokens[at + 1:], number, short_ok) or _matches(tokens[:at], number, short_ok))
    out, seen = [], []
    for _score, off, point, e in found:
        if len(out) == limit:
            break
        # the same name in the same area once (a shop chain, a name the map has twice)
        key = (e["label"], e["sub"])
        if any(k == key and abs(p[0] - e["point"][0]) + abs(p[1] - e["point"][1]) < 0.02 for k, p in seen):
            continue
        seen.append((key, e["point"]))
        label = f"{e['label']} {number}" if number and e["street"] else e["label"]
        out.append({"label": label, "sub": e["sub"], "lat": point[0], "lng": point[1], "exact": off == 0,
                    "street": e["street"]})
    return out
