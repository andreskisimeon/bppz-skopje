"""
Find a typed address on the map of Skopje, on this PC: no outside service. The list (aktivni/map/adresi.json) is
made from the map file by deploy/build_addresses.py: streets, the house numbers OpenStreetMap has, villages,
neighbourhoods and named spots.

search("Партизански одреди 15") -> [{"label", "sub", "lat", "lng", "exact"}, ...], best first.
Latin letters are read as Macedonian ("partizanski odredi"), "ул." / "бул." / "бр." / "с." are ignored.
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
        "скопје", "ulica", "ul", "bul"}
NUMBER = re.compile(r"^\d+[а-шa-z]?(/\d+)?$")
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
                            "words": _words(name), "extra": norm(area) + norm(latin), "rank": 0})
        for name, latin, kind, area, point in raw["places"]:
            what = KINDS.get(kind, "")
            entries.append({"label": name, "sub": ", ".join(x for x in (what, area) if x), "point": point, "nums": {},
                            "street": False, "words": _words(name), "extra": norm(area) + norm(latin),
                            "rank": 0 if kind in AREA_KINDS else (2 if kind == "bus_stop" else 1)})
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
    """The house's point; else the nearest number the map has on that street (not exact)."""
    if number in nums:
        return nums[number], True
    want = re.match(r"\d+", number)
    if not want or not nums:
        return None, False
    n = int(want.group())
    known = [(int(m.group()), k) for k in nums if (m := re.match(r"\d+", k))]
    if not known:
        return None, False
    # same side of the street (odd/even) first, then the nearest number
    _, key = min(known, key=lambda t: (t[0] % 2 != n % 2, abs(t[0] - n)))
    return nums[key], False


def search(query, limit=6):
    tokens = [t for t in norm(query) if t not in SKIP]
    number = None
    if tokens and NUMBER.match(tokens[-1]) and len(tokens) > 1:
        number = tokens.pop()
    if not tokens or sum(len(t) for t in tokens) < 3:
        return []
    found = []
    for e in _load():
        score = 0
        for t in tokens:
            s = _word_score(t, e["words"]) or (_word_score(t, e["extra"]) and 1)
            if not s:
                break
            score += s
        else:
            if e["words"] and e["words"][0].startswith(tokens[0]):
                score += 1
            score -= len(e["words"]) * 0.1 + e["rank"]  # shorter names and streets first
            found.append((score, e))
    found.sort(key=lambda t: -t[0])
    out, seen = [], []
    for score, e in found:
        if len(out) == limit:
            break
        # the same name in the same area once (a shop chain, a name the map has twice)
        key = (e["label"], e["sub"])
        if any(k == key and abs(p[0] - e["point"][0]) + abs(p[1] - e["point"][1]) < 0.02 for k, p in seen):
            continue
        seen.append((key, e["point"]))
        point, exact, label = e["point"], not number, e["label"]
        if number and e["street"]:
            p, exact = _number_point(e["nums"], number)
            point = p or point
            label = f"{label} {number}"
        out.append({"label": label, "sub": e["sub"], "lat": point[0], "lng": point[1], "exact": exact,
                    "street": e["street"]})
    return out
