"""
What the assistant can look at: read-only tables, each limited to what the asking user may see on the pages themselves.

Every column says whether its values may leave this server:
  SEND    sent as it is
  STAFF   a person: sent as a code, [V12]; the name is put back here (asistent/maska.py)
  HERE    never sent (addresses, sick leave, drivers, service numbers). Only in the Excel files, which are made here.
"""

import re
import json
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal

from django.db import connection, transaction
from django.db.models import Q
from django.utils import timezone

from aktivni.models import AktivenPozar
from smeni import days, raspored
from smeni.models import Otsustvo, Postavki, Smena, visible_shifts
from statistika.reports import BY_KEY, REPORTS
from vozila import izvestaj as vozila_izvestaj
from vozila.models import Izlez, Vozilo

SEND, STAFF, HERE = "send", "staff", "here"
MAX_SENT_ROWS = 150
MAX_DAYS = 3700  # ten years


class DataError(Exception):
    """Shown to the assistant, which corrects the request or explains it to the user."""


@dataclass
class Col:
    label: str
    access: str = SEND
    fmt: str = ""  # Excel number format
    total: bool = False


@dataclass
class Table:
    cols: list
    rows: list
    notes: list = field(default_factory=list)
    hold: object = None  # row -> True: the row stays here (counted, in Excel, not sent)

    def totals(self):
        if not self.rows or not any(c.total for c in self.cols):
            return None
        return [sum((r[i] or 0) for r in self.rows) if c.total else None for i, c in enumerate(self.cols)]

    def _sent(self, label, param):
        """Only a column that is sent: the order or the groups would give away the others."""
        name = _pick(label, [c.label for c in self.cols if c.access == SEND], param)
        return name, next(i for i, c in enumerate(self.cols) if c.label == name)

    def group(self, label):
        """One row per value (a date: per month) with the number of rows and the totals, the most rows first."""
        for i, c in enumerate(self.cols):
            people = [r[i] for r in self.rows]
            if c.access == STAFF and latin(label) in latin(c.label) and len(set(people)) == len(people):
                return self  # one row per person already
        name, by = self._sent(label, "grupiraj_po")
        sums = [i for i, c in enumerate(self.cols) if c.total and c.access == SEND and i != by]
        groups = {}
        for r in self.rows:
            if not (self.hold and self.hold(r)):
                v = r[by]
                if isinstance(v, datetime) and timezone.is_aware(v):
                    v = timezone.localtime(v)
                groups.setdefault(f"{v:%m.%Y}" if isinstance(v, date) else v if v not in (None, "") else "(празно)", []).append(r)
        rows = [[key, len(rs)] + [sum((r[i] or 0) for r in rs) for i in sums] for key, rs in groups.items()]
        return Table([Col(name), Col("Број на редови", total=True)] + [self.cols[i] for i in sums],
                     sorted(rows, key=lambda r: (-r[1], str(r[0]))), [*self.notes, f"Збирови по „{name}“, од сите редови."])

    def sort(self, label, smallest_first=False):
        name, i = self._sent(label, "podredi_po")
        empty = [r for r in self.rows if r[i] in (None, "")]
        self.rows = sorted((r for r in self.rows if r[i] not in (None, "")), key=lambda r: r[i], reverse=not smallest_first) + empty
        self.notes.append(f"Подредено по „{name}“, {'најмалото' if smallest_first else 'најголемото'} прво.")


@dataclass
class Source:
    title: str
    about: str  # for the assistant
    perm: str
    params: tuple
    run: object


# ------------------------------------------------------------------ parameters

def _date(value, name):
    try:
        d = date.fromisoformat(str(value))
    except ValueError:
        raise DataError(f"{name}: датумот мора да е ГГГГ-ММ-ДД.") from None
    if not 1990 <= d.year <= 2100:
        raise DataError(f"{name}: годината мора да е 1990–2100.")
    return d


def _period(p, required=True):
    if not p.get("od") and not p.get("do") and not required:
        return None, None
    if not p.get("od") or not p.get("do"):
        raise DataError("Потребни се и od и do.")
    od, do = _date(p["od"], "od"), _date(p["do"], "do")
    if do < od:
        raise DataError("do е пред od.")
    if (do - od).days > MAX_DAYS:
        raise DataError("Периодот е подолг од 10 години.")
    return od, do


def _int(p, name, low, high, required=False):
    if p.get(name) is None:
        if required:
            raise DataError(f"Потребно е {name}.")
        return None
    try:
        n = int(p[name])
    except (TypeError, ValueError):
        raise DataError(f"{name} мора да е број.") from None
    if not low <= n <= high:
        raise DataError(f"{name} мора да е од {low} до {high}.")
    return n


LATIN = str.maketrans({**dict(zip("абвгдежзијклмнопрстуфхцчш", "abvgdezzijklmnoprstufhccs")),
                       "ѓ": "gj", "ѕ": "dz", "љ": "lj", "њ": "nj", "ќ": "kj", "џ": "dz", "š": "s", "č": "c", "ž": "z"})


def latin(text):
    return str(text).casefold().translate(LATIN)


DAY_WORDS = {"денес": 0, "вечер": 0, "вечерва": 0, "ноќва": 0, "утре": 1, "задутре": 2, "вчера": -1, "завчера": -2}
WEEKDAY_STEMS = ("понеделн", "вторн", "сред", "четврт", "пет", "сабот", "недел")


def day_from_words(value):
    """„сабота“ → the date of the coming one (today counts), „минатата сабота“ → the last one. Anything else as it was."""
    text, today = str(value).casefold().strip(), timezone.localdate()
    for word in text.split():
        if word in DAY_WORDS:
            return (today + timedelta(days=DAY_WORDS[word])).isoformat()
    found = [n for n, stem in enumerate(WEEKDAY_STEMS) if any(w.startswith(stem) for w in text.split())]
    if len(found) != 1:
        return value
    ahead = (found[0] - today.weekday()) % 7
    return (today + timedelta(days=ahead - 7 if "минат" in text else ahead)).isoformat()


def clean(given):
    """
    The assistant's parameters without its slips that leave no doubt: Cyrillic letters inside our Latin names
    („mesец“), and an employee as the code instead of the number ([V12]). Days in words become dates here: it counts badly.
    """
    out = {latin(k): v for k, v in given.items()}
    for name in ("izvor", "izvestaj"):
        if isinstance(out.get(name), str):
            out[name] = latin(out[name]).strip()
    if isinstance(out.get("vraboten"), str) and (code := re.fullmatch(r"\s*\[?[VvВв](\d{1,9})\]?\s*", out["vraboten"])):
        out["vraboten"] = int(code[1])
    for name in ("datum", "od", "do"):
        if out.get(name):
            out[name] = day_from_words(out[name])
    if isinstance(out.get("tabeli"), list):
        out["tabeli"] = [clean(t) if isinstance(t, dict) else t for t in out["tabeli"]]
    return out


def _pick(value, options, name):
    """One of `options` (names) by what was typed: the same name, or the only one that contains it."""
    if not value:
        return None
    want = " ".join(str(value).split()).casefold()
    exact = [o for o in options if o.casefold() == want]
    found = exact or [o for o in options if want in o.casefold()] or [o for o in options if latin(o) == latin(want)]
    if len(found) != 1:
        raise DataError(f"{name}: нема точно една „{value}“. Можни се: {', '.join(options)}.")
    return found[0]


def _shifts(user, p):
    allowed = visible_shifts(user)
    if not allowed:
        raise DataError("Корисникот нема доделена смена, па не гледа вработени.")
    smena = _int(p, "smena", 1, 4)
    if smena and smena not in allowed:
        raise DataError(f"Корисникот ги гледа само: смена {', '.join(map(str, allowed))}.")
    return [smena] if smena else allowed


# ------------------------------------------------------------------ sheets and statistics

STAYS_HERE = {"Улица и број", "Локација"}
FORMATS = {"num": "#,##0.00", "num1": "#,##0.0#"}


def _report(key, year=None):
    from statistika.views import run

    rep = BY_KEY[key]
    rows, _ = run(rep, year)
    cols = [Col(c.label, HERE if c.label in STAYS_HERE else SEND, FORMATS.get(c.kind, ""), c.total) for c in rep.columns]
    if rep.columns[0].kind == "link":  # record id, year, number: one column with the sheet's number instead
        name = "П-1" if rep.form == "P-1" else "П-2"
        cols = [Col("Лист")] + cols[3:]
        rows = [[f"{name} {r[2]}/{r[1]}"] + r[3:] for r in rows]
    return Table(cols, rows)


def _sheets(key):
    def run(user, p):
        od, do = _period(p, required=False)
        table = _report(key)
        at = {c.label: i for i, c in enumerate(table.cols)}
        if p.get("opstina"):
            from codebooks.models import Opstina

            name = _pick(p["opstina"], list(Opstina.objects.order_by("sifra").values_list("naziv", flat=True)), "opstina")
            table.rows = [r for r in table.rows if r[at["Општина"]] == name]
        if od:
            unknown = sum(r[at["Настанал"]] is None for r in table.rows)
            table.rows = [r for r in table.rows if r[at["Настанал"]] and od <= r[at["Настанал"]].date() <= do]
            if unknown:
                table.notes.append(f"Уште {unknown} листови немаат време на настанување, па не се вброени.")
        return table
    return run


STATISTICS = {r.key: f"{'П-1' if r.form == 'P-1' else 'П-2'} {r.title}" for r in REPORTS if not r.key.endswith("pregled")}


def _statistics(user, p):
    if p.get("izvestaj") not in STATISTICS:
        raise DataError("izvestaj мора да е едно од: " + "; ".join(f"{k} = {v}" for k, v in STATISTICS.items()))
    table = _report(p["izvestaj"], _int(p, "godina", 1990, 2100))
    if BY_KEY[p["izvestaj"]].note:
        table.notes.append(BY_KEY[p["izvestaj"]].note)
    return table


# ------------------------------------------------------------------ active fires

def _fires(user, p):
    od, do = _period(p, required=False)
    qs = AktivenPozar.objects.select_related("opstina", "smena")
    if od:
        start, end = vozila_izvestaj.day_limits(od, do)
        qs = qs.filter(prijaven__gte=start, prijaven__lt=end)
    else:
        qs = qs.filter(likvidiran__isnull=True)
    rows = [[f.prijaven, f.get_status_display(), f.get_vid_display(), f.opstina.naziv if f.opstina else "", f.adresa,
             f.lokaliziran, f.likvidiran, str(f.smena or ""), f.pozarnikari, ", ".join(f.vozila_list), f.rakovodi, f.opis]
            for f in qs.order_by("prijaven")]
    return Table([Col("Пријавен"), Col("Состојба"), Col("Вид"), Col("Општина"), Col("Адреса", HERE), Col("Локализиран"),
                  Col("Ликвидиран"), Col("Смена"), Col("Пожарникари"), Col("Возила"), Col("Раководи", HERE),
                  Col("Опис", HERE)], rows, [] if od else ["Само пожарите што сè уште не се ликвидирани."])


# ------------------------------------------------------------------ shifts and staff

def _duty(user, p):
    d = _date(p.get("datum") or "", "datum")
    if not raspored.FIRST_DAY <= d <= raspored.LAST_DAY:
        raise DataError("Нема распоред за тој датум.")
    shifts = visible_shifts(user) if user.has_perm("smeni.view_vraboten") else []
    roster = days.day_roster(d, shifts)
    smeni = {s.broj: s for s in Smena.objects.all()}
    rows = []
    for name, number, people in (("дневна 07–19", roster["plan"].day, roster["day"]),
                                 ("ноќна 19–07", roster["plan"].night, roster["night"])):
        shift = str(smeni[number])
        if people:
            rows += [[name, shift, e, "на работа"] for e, _ in people]
        else:
            rows.append([name, shift, None, ""])
    rows += [["", "", e, "отсутен"] for e, _ in roster["away"]]
    which = (f"{raspored.WEEKDAYS[d.weekday()]} {d:%d.%m.%Y}: дневна {smeni[roster['plan'].day]}, "
             f"ноќна {smeni[roster['plan'].night]}.")
    notes = [which, f"Вкупно на работа: дневна {len(roster['day'])}, ноќна {len(roster['night'])}; отсутни {len(roster['away'])}."]
    if not shifts:
        notes = [which, "Корисникот не ги гледа имињата на вработените, само смените."]
    elif len(shifts) < 4:
        notes.append(f"Корисникот ги гледа само вработените од смена {', '.join(map(str, shifts))}.")
    return Table([Col("Дел од денот"), Col("Смена на должност"), Col("Вработен", STAFF), Col("Состојба")], rows, notes)


# Absences go out only as one number per person: next to the others, "sick" could be worked out by subtraction.
HOURS = [("Одработени", "worked", SEND), ("Дневни (06–22)", "day", SEND), ("Ноќни (22–06)", "night", SEND),
         ("Недела", "sunday", SEND), ("Празник", "holiday", SEND), ("Отсуства вкупно", None, SEND),
         ("Годишен одмор", "vacation", HERE), ("Боледување", "sick", HERE), ("Платено отсуство", "paid", HERE),
         ("Вкупно", "total", SEND), ("Норма", "norm", SEND), ("Разлика", "difference", SEND)]


def _staff_hours(user, p):
    y, m = _int(p, "godina", 1990, 2100, True), _int(p, "mesec", 1, 12, True)
    only = _int(p, "vraboten", 1, 10**9)
    rows = []
    for s in _shifts(user, p):
        shift = str(Smena.objects.get(pk=s))
        for r in raspored.month_report(y, m, s)["rows"]:
            if only in (None, r.employee.pk):
                rows.append([shift, r.employee.sluzben_broj or "", r.employee, r.employee.rabotno_mesto]
                            + [getattr(r, key) if key else r.vacation + r.sick + r.paid for _, key, _ in HOURS])
    return Table([Col("Смена"), Col("Службен број", HERE), Col("Вработен", STAFF), Col("Работно место", HERE)]
                 + [Col(label, access, "", True) for label, _, access in HOURS], rows)


def _absences(user, p):
    od, do = _period(p)
    shifts = _shifts(user, p)
    q = Q(vraboten__smena_id__in=shifts)
    if not p.get("smena") and user.has_perm("smeni.view_site_smeni"):
        q |= Q(vraboten__smena__isnull=True)
    if only := _int(p, "vraboten", 1, 10**9):
        q &= Q(vraboten_id=only)
    found = Otsustvo.objects.filter(q, od__lte=do, do__gte=od).select_related("vraboten", "vraboten__smena").order_by("od", "id")
    rows = [[a.vraboten, str(a.vraboten.smena or ""), a.get_vid_display(), a.od, a.do, raspored.leave_days(a.od, a.do)]
            for a in found]
    sick = dict(Otsustvo._meta.get_field("vid").choices)["B"]
    return Table([Col("Вработен", STAFF), Col("Смена"), Col("Вид"), Col("Од"), Col("До"), Col("Работни денови")], rows,
                 hold=lambda r: r[2] == sick)


# ------------------------------------------------------------------ vehicles

def _vehicle_filter(p):
    od, do = _period(p)
    name = _pick(p.get("vozilo"), list(Vozilo.objects.values_list("ime", flat=True)), "vozilo")
    namena = p.get("namena") or None
    if namena and namena not in Izlez.Namena.values:
        raise DataError("namena мора да е едно од: " + ", ".join(f"{k} = {v}" for k, v in Izlez.Namena.choices))
    return {"od": od, "do": do, "vozilo": Vozilo.objects.get(ime=name) if name else None, "namena": namena}


def _vehicle_hours(user, p):
    rep, h = vozila_izvestaj.report(**_vehicle_filter(p)), vozila_izvestaj.hours
    rows = [[r.vozilo.ime, r.izlezi, h(r.vreme), h(r.pozar), h(r.drugo), r.motocasovi, r.km, r.nadvor] for r in rep["rows"]]
    out = rep["total"].nadvor
    return Table([Col("Возило"), Col("Излези", total=True), Col("Часови вкупно", fmt="#,##0.00", total=True),
                  Col("Часови на пожари", fmt="#,##0.00", total=True), Col("Часови друго", fmt="#,##0.00", total=True),
                  Col("Моточасови (пумпа)", fmt="#,##0.00", total=True), Col("Километри", total=True),
                  Col("Без внесено враќање", total=True)], rows,
                 ["Часовите се децимални: 3,5 = 3 ч 30 мин."]
                 + ([f"{out} излези немаат внесено враќање: нивните часови не се во збирот."] if out else []))


def _vehicle_trips(user, p):
    h = vozila_izvestaj.hours
    rows = [[t.vozilo.ime, t.trgna, t.vrati, h(t.traenje) if t.vrati else None, t.get_namena_display(), str(t.smena or ""),
             t.pozar.adresa if t.pozar else "", t.vozac, t.motocasovi, t.km, t.zabeleska]
            for t in vozila_izvestaj.trips(**_vehicle_filter(p))]
    return Table([Col("Возило"), Col("Тргна"), Col("Се врати"), Col("Часови", fmt="#,##0.00", total=True), Col("Намена"),
                  Col("Смена"), Col("Пожар – адреса", HERE), Col("Возач", HERE), Col("Моточасови (пумпа)", fmt="#,##0.00", total=True),
                  Col("Километри", total=True), Col("Забелешка", HERE)], rows, ["Без „Се врати“: возилото е надвор."])


SOURCES = {
    "listovi_p1": Source("Листови П-1", "Пожари во објекти, по еден ред за лист: време, општина, објект, причина, штета, "
                         "површина, жртви, одзив. Без od/do: сите години.", "p1.view_pozar", ("od", "do", "opstina"), _sheets("p1-pregled")),
    "listovi_p2": Source("Листови П-2", "Пожари на отворен простор, по еден ред за лист. Без od/do: сите години.",
                         "p2.view_pozar2", ("od", "do", "opstina"), _sheets("p2-pregled")),
    "statistika": Source("Статистика", "Готовите статистички прегледи; izvestaj е задолжително, godina по желба: "
                         + "; ".join(f"{k} = {v}" for k, v in STATISTICS.items()) + ".",
                         "statistika.view_statistika", ("izvestaj", "godina"), _statistics),
    "aktivni_pozari": Source("Активни пожари", "Пожарите на картата. Без od/do: само тие што траат сега; со od/do: сите "
                             "пријавени во периодот.", "aktivni.view_aktivenpozar", ("od", "do"), _fires),
    "dezurstvo": Source("Дежурство", "Кои смени и кои луѓе работат на еден datum (дневна и ноќна) и кои се отсутни.",
                        "smeni.view_raspored", ("datum",), _duty),
    "casovi_vraboteni": Source("Работни часови на вработените", "За еден месец (godina, mesec), по вработен: одработени, ноќни, "
                               "недела, празник, отсуства, вкупно, норма, разлика. Без smena: сите смени. Ова е пресметката за плата.",
                               "smeni.view_casovi", ("godina", "mesec", "smena", "vraboten"), _staff_hours),
    "otsustva": Source("Отсуства", "Годишни одмори и платени отсуства што паѓаат во периодот od–do. Боледувањата се само "
                       "избројани; поединечно ги има во Excel.", "smeni.view_otsustvo", ("od", "do", "smena", "vraboten"), _absences),
    "casovi_vozila": Source("Работни часови на возилата", "Збир по возило за периодот od–do: излези, часови, километри.",
                            "vozila.view_izlez", ("od", "do", "vozilo", "namena"), _vehicle_hours),
    "izlezi_vozila": Source("Излези на возилата", "Секој излез во периодот od–do: кога тргнало и кога се вратило возилото.",
                            "vozila.view_izlez", ("od", "do", "vozilo", "namena"), _vehicle_trips),
}


def table(user, key, params):
    """The table of source `key`, as this user may see it."""
    source = SOURCES.get(key)
    if source is None:
        raise DataError("Непознати податоци. Можни се: " + ", ".join(SOURCES))
    if not user.has_perm(source.perm):
        raise DataError(f"Корисникот нема дозвола за: {source.title}.")
    if not isinstance(params, dict):
        raise DataError("Непознати параметри.")
    params = {k: v for k, v in params.items() if v not in (None, "")}
    if extra := set(params) - set(source.params):  # never ignored: the answer would look filtered and not be
        raise DataError(f"{key} не прима: {', '.join(sorted(extra))}. Прима: {', '.join(source.params)}.")
    Postavki.current()  # made on first use: before the read-only part
    with transaction.atomic():
        with connection.cursor() as c:
            c.execute("SET TRANSACTION READ ONLY")  # the database itself refuses any change from here
        found = source.run(user, params)
        transaction.set_rollback(True)
    return found


def describe(key, params):
    """What was looked at, for the line under the answer."""
    parts = []
    for name, value in (params or {}).items():
        if value in (None, ""):
            continue
        try:
            value = f"{date.fromisoformat(str(value)):%d.%m.%Y}"
        except ValueError:
            value = STATISTICS.get(value) or dict(Izlez.Namena.choices).get(value) or str(value)
        parts.append({"od": f"од {value}", "do": f"до {value}", "smena": f"смена {value}", "mesec": f"месец {value}",
                      "vraboten": f"[V{value}]",
                      "godina": f"година {value}"}.get(name, value))
    return SOURCES[key].title + (f" ({', '.join(parts)})" if parts else "")


def plain(value):
    """A value as it is sent: dates the Macedonian way, numbers as numbers."""
    if isinstance(value, datetime):
        return f"{timezone.localtime(value) if timezone.is_aware(value) else value:%d.%m.%Y %H:%M}"
    if isinstance(value, date):
        return f"{value:%d.%m.%Y}"
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, timedelta):
        return vozila_izvestaj.hours(value)
    return value


def for_sending(t, max_chars=60_000):
    """The part of a table that may leave this server (see the top of this file), as plain data; a long one is cut."""
    shown = [i for i, c in enumerate(t.cols) if c.access != HERE]

    def out(row):
        return [(f"[V{row[i].pk}]" if row[i] is not None else None) if t.cols[i].access == STAFF else plain(row[i]) for i in shown]

    rows = [r for r in t.rows if not (t.hold and t.hold(r))]
    notes, held = list(t.notes), len(t.rows) - len(rows)
    sent = []
    for r in rows[:MAX_SENT_ROWS]:
        sent.append(out(r))
        max_chars -= len(json.dumps(sent[-1], ensure_ascii=False, default=str))
        if max_chars < 0:
            break
    data = {"koloni": [t.cols[i].label for i in shown], "redovi": sent, "broj_redovi": len(rows)}
    if t.hold:  # a number of its own: broj_redovi was once taken for it
        data = {"broj_na_boleduvanja": held, "kolku_se_drugite_otsustva": len(rows), **data}
        notes.append(f"Боледувања: {held}. Тие не се во redovi, broj_redovi и vkupno, и не ти се испраќа чии се. Корисникот ги "
                     "гледа имињата во Смени → Отсуства, или во Excel ако побара.")
    if len(rows) > len(sent):
        notes.append(f"Прикажани се само првите {len(sent)} од {len(rows)} редови. За сите редови се: broj_redovi, vkupno, najgolemo и "
                     "najmalo. За да ги видиш редовите со најголеми или најмали вредности: podredi_po. Не набројувај како да се сите.")
        extremes = {t.cols[i].label: sorted(plain(r[i]) for r in rows if r[i] is not None)
                    for i in shown if t.cols[i].total}  # worked out here, over all rows, not by the assistant
        for name, k in (("najgolemo", -1), ("najmalo", 0)):
            data[name] = {label: {"vrednost": v[k], "redovi_so_taa_vrednost": v.count(v[k])} for label, v in extremes.items() if v}
        if people := [i for i in shown if t.cols[i].access == STAFF]:  # three of them, so it need not go through the rows
            for i in shown:
                if best := data["najgolemo"].get(t.cols[i].label):
                    best["na_primer"] = [f"[V{r[people[0]].pk}]" for r in rows
                                         if r[people[0]] is not None and r[i] is not None and plain(r[i]) == best["vrednost"]][:3]
    if totals := t.totals():
        data["vkupno"] = {t.cols[i].label: plain(totals[i]) for i in shown if t.cols[i].total}
    if here := [c.label for c in t.cols if c.access == HERE]:
        data["koloni_samo_vo_excel"] = here
    if notes:
        data["napomeni"] = notes
    return data
