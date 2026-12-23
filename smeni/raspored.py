"""
Rotation and hours.

Everything here computes exactly what the commander's app computes (brigade decision 17.11.2026): the
rotation, the day codes, the holiday-per-employee rule, the hours of each shift, leave hours, the monthly
norm and the difference to it. tests/test_smeni.py runs the app's own code (tests/fixtures/app_hours.js,
cut unchanged from its bundle) and compares every person and number for six months.
"""

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta


DAY, NIGHT, OFF1, OFF2 = "DAY", "NIGHT", "OFF1", "OFF2"
FIRST_DAY, LAST_DAY = date(1990, 1, 1), date(2100, 12, 31)  # dates the schedule accepts (a wrong year is a typo)
LEAVE_HOURS = 8  # per weekday of ГО / Б / ПО

# Day of the 4-day cycle -> which shift is on day, night, first and second day off (demo table `st`).
CYCLE = {
    0: {DAY: 1, NIGHT: 2, OFF1: 3, OFF2: 4},
    1: {DAY: 4, NIGHT: 1, OFF1: 2, OFF2: 3},
    2: {DAY: 3, NIGHT: 4, OFF1: 1, OFF2: 2},
    3: {DAY: 2, NIGHT: 3, OFF1: 4, OFF2: 1},
}
PHASE_CODE = {DAY: "Д", NIGHT: "Н", OFF1: "·", OFF2: "·"}
MONTHS = ["", "јануари", "февруари", "март", "април", "мај", "јуни", "јули", "август", "септември", "октомври",
          "ноември", "декември"]
WEEKDAYS = ["Пон", "Вто", "Сре", "Чет", "Пет", "Саб", "Нед"]


@dataclass
class DayPlan:
    date: date
    day: int
    night: int
    off: tuple
    anchor: date = None

    def phase_of(self, shift):
        if shift == self.day:
            return DAY
        if shift == self.night:
            return NIGHT
        return OFF1 if shift == self.off[0] else OFF2


def day_plan(d, anchor):
    phases = CYCLE[(d - anchor).days % 4]
    return DayPlan(d, phases[DAY], phases[NIGHT], (phases[OFF1], phases[OFF2]), anchor)


def month_days(year, month):
    return [date(year, month, i) for i in range(1, calendar.monthrange(year, month)[1] + 1)]


def month_plan(year, month, anchor):
    return [day_plan(d, anchor) for d in month_days(year, month)]


def is_weekday(d):
    return d.weekday() < 5


def holidays_in(start, end):
    """{date: [Praznik]} for fixed (every year) and one-off holidays between start and end."""
    from .models import Praznik

    out = {}
    for p in Praznik.objects.all():
        years = [p.godina] if p.godina else range(start.year, end.year + 1)
        for y in years:
            try:
                d = date(y, p.mesec, p.den)
            except ValueError:
                continue
            if start <= d <= end:
                out.setdefault(d, []).append(p)
    return out


def holiday_for(employee, holidays_that_day):
    """The holiday that is a day off for this employee (state first, then religion, then community), or None."""
    for vid in ("state", "religious", "nationality"):
        for p in holidays_that_day:
            if p.vid == vid and p.applies_to(employee):
                return p
    return None


@dataclass
class EmployeeMonth:
    employee: object
    cells: list = field(default_factory=list)  # (code, css, title)
    worked: int = 0      # hours worked, by calendar day
    night: int = 0       # of them 22:00–06:00
    sunday: int = 0      # of them on a Sunday
    holiday: int = 0     # of them on one of the employee's public holidays
    vacation: int = 0
    sick: int = 0
    paid: int = 0
    norm: int = 0        # working days (Mon–Fri, without state holidays) x 8 h, as in the commander's app

    @property
    def day(self):
        """Hours worked outside 22:00–06:00."""
        return self.worked - self.night

    @property
    def total(self):
        return self.worked + self.vacation + self.sick + self.paid

    @property
    def difference(self):
        """Above the norm (overtime) when positive, below it when negative."""
        return self.total - self.norm


# Hours as in the commander's app (brigade decision 17.11.2026: "identical to the app"). A shift's 12 hours all
# belong to the date it starts on: a day shift gives 12 day hours, a night shift 8 night hours (22–06) and
# 4 day hours. A Sunday or holiday start date makes all 12 hours Sunday / holiday hours. Every shift is 12 h.
SHIFT_HOURS = {DAY: (12, 0), NIGHT: (12, 8)}  # (hours, of them night hours 22–06)


def shift_stats(plan, anchor=None):
    """Per shift: shifts started in the month and their hours (the app's `ht`)."""
    stats = {s: {"day": 0, "night": 0, "shifts": 0, "hours": 0, "night_hours": 0, "sunday": 0, "off": 0} for s in (1, 2, 3, 4)}
    for p in plan:
        for s, phase in ((p.day, DAY), (p.night, NIGHT)):
            hours, night = SHIFT_HOURS[phase]
            st = stats[s]
            st["day" if phase == DAY else "night"] += 1
            st["shifts"] += 1
            st["hours"] += hours
            st["night_hours"] += night
            if p.date.weekday() == 6:
                st["sunday"] += hours
        for s in p.off:
            stats[s]["off"] += 1
    return stats


LEAVE_FIELD = {"GO": "vacation", "B": "sick", "PO": "paid"}


def shift_history(employee_ids):
    """{employee id: [(od, shift)] sorted by date} from VoSmena, for shift_on()."""
    from .models import VoSmena

    out = {}
    for od, vid, smena in VoSmena.objects.filter(vraboten_id__in=employee_ids).order_by("od").values_list(
            "od", "vraboten_id", "smena_id"):
        out.setdefault(vid, []).append((od, smena))
    return out


def shift_on(employee, d, history=None):
    """The employee's shift on date d. history: this employee's list from shift_history(); None = read it now."""
    if history is None:
        history = shift_history([employee.pk]).get(employee.pk, [])
    shift = employee.smena_id
    for od, smena in history:
        if od > d:
            break
        shift = smena
    return shift


CHANGE_PHASE = {"D": DAY, "N": NIGHT, "OFF": None}
PHASE_NAME = {DAY: "денска", NIGHT: "ноќна", None: "слободен"}


def listed_shift(employee, days, history):
    """The shift whose hours table lists the employee for these days: the last shift they had in them."""
    for d in reversed(days):
        shift = shift_on(employee, d, history)
        if shift is not None:
            return shift
    return None


def employee_month(employee, plan, absences, holidays, anchor=None, changes=None, history=()):
    """Hours of one employee for a month, exactly as the commander's app computes them (component `dw`, `D`).
    absences: Otsustvo list of this employee. changes: {date: "D" | "N" | "OFF"}, days set by hand in the hours
    table (IzmenaDen) that replace the schedule; without them the result is the app's. history: the employee's
    shifts by date (shift_history), so a month keeps the shift the employee had on each day."""
    row = EmployeeMonth(employee)
    changes = changes or {}

    def absence_on(d):
        return next((a for a in absences if a.od <= d <= a.do), None)

    for p in plan:
        d = p.date
        absence = absence_on(d)
        hol = holiday_for(employee, holidays.get(d, []))
        # Norm (`ne`): Mon–Fri without state holidays, x 8 h, the same for everyone.
        if is_weekday(d) and not any(h.vid == "state" for h in holidays.get(d, [])):
            row.norm += LEAVE_HOURS
        if absence is not None:
            # ГО / Б / ПО: 8 h on every weekday (holidays included), nothing on Saturday and Sunday.
            if is_weekday(d):
                field_name = LEAVE_FIELD[absence.vid]
                setattr(row, field_name, getattr(row, field_name) + LEAVE_HOURS)
                row.cells.append((absence.kratko, f"c-{absence.vid.lower()}", absence.get_vid_display()))
            else:
                row.cells.append((absence.kratko, f"c-{absence.vid.lower()} c-free",
                                  f"{absence.get_vid_display()} · не се брои (викенд)"))
            continue
        phase = p.phase_of(shift_on(employee, d, history))
        planned = phase if phase in (DAY, NIGHT) else None
        changed = d in changes
        if changed:
            phase = CHANGE_PHASE[changes[d]]
        mark = f" · изменето (по распоред: {PHASE_NAME[planned]})" if changed else ""
        if phase in (DAY, NIGHT):
            hours, night = SHIFT_HOURS[phase]
            row.worked += hours
            row.night += night
            if d.weekday() == 6:
                row.sunday += hours
            if hol is not None:
                row.holiday += hours
            title = ("Денска 07–19" if phase == DAY else "Ноќна 19–07") + (f" · {hol.naziv}" if hol else "") + mark
            row.cells.append((PHASE_CODE[phase], ("c-day" if phase == DAY else "c-night") + (" c-edit" if changed else ""), title))
        else:
            row.cells.append(("·", "c-off" + (" c-edit" if changed else ""), "Слободен" + (f" · {hol.naziv}" if hol else "") + mark))
    return row


def month_report(year, month, smena=None, anchor=None):
    """Monthly matrix for one shift (or all): rows per employee plus totals."""
    from .models import IzmenaDen, Otsustvo, Postavki, Vraboten

    anchor = anchor or Postavki.current().anchor
    plan = month_plan(year, month, anchor)
    first, last = plan[0].date, plan[-1].date
    holidays = holidays_in(first, last)
    employees = list(Vraboten.objects.filter(aktiven=True).select_related("smena"))
    history = shift_history([e.pk for e in employees])
    # Listed under the last shift held in the month (hours still follow each day's shift); never in a shift = not listed.
    days = [p.date for p in plan]
    listed = {e.pk: listed_shift(e, days, history.get(e.pk, [])) for e in employees}
    employees = [e for e in employees if listed[e.pk] is not None and (not smena or listed[e.pk] == smena)]
    absences = {}
    for a in Otsustvo.objects.filter(od__lte=last, do__gte=first, vraboten__in=employees):
        absences.setdefault(a.vraboten_id, []).append(a)
    changes = {}
    for c in IzmenaDen.objects.filter(datum__range=(first, last), vraboten__in=employees):
        changes.setdefault(c.vraboten_id, {})[c.datum] = c.vid
    rows = [employee_month(e, plan, absences.get(e.pk, []), holidays, anchor, changes.get(e.pk),
                           history.get(e.pk, [])) for e in employees]
    keys = ["worked", "day", "night", "sunday", "holiday", "vacation", "sick", "paid", "total", "norm", "difference"]
    totals = {k: sum(getattr(r, k) for r in rows) for k in keys}
    return {"plan": plan, "rows": rows, "totals": totals, "holidays": holidays, "stats": shift_stats(plan, anchor),
            "anchor": anchor, "history": history}


def leave_days(start, end):
    """Days of leave that count: Monday to Friday, holidays included (the app's `Dt` / `Et`)."""
    n, d = 0, start
    while d <= end:
        n += is_weekday(d)
        d += timedelta(days=1)
    return n


def now_on_duty(now, anchor):
    """Which shift is on duty right now and which one is next (demo `pt`)."""
    minutes = now.hour * 60 + now.minute
    today = now.date()
    if 7 * 60 <= minutes < 19 * 60:
        p = day_plan(today, anchor)
        return {"shift": p.day, "phase": DAY, "next": p.night, "next_phase": NIGHT, "next_at": "19:00"}
    if minutes >= 19 * 60:
        return {"shift": day_plan(today, anchor).night, "phase": NIGHT,
                "next": day_plan(today + timedelta(days=1), anchor).day, "next_phase": DAY, "next_at": "07:00 утре"}
    return {"shift": day_plan(today - timedelta(days=1), anchor).night, "phase": NIGHT,
            "next": day_plan(today, anchor).day, "next_phase": DAY, "next_at": "07:00"}
