"""
Rotation and hours, the same calculation as the commander's demo
(reference/commander-demo/app-readable.js: ft / ht / Ct and the monthly report).
Verified against the demo's own code in tests/test_smeni.py.
"""

import calendar
from dataclasses import dataclass, field
from datetime import date, timedelta

DAY, NIGHT, OFF1, OFF2 = "DAY", "NIGHT", "OFF1", "OFF2"
DAY_HOURS = NIGHT_HOURS = 12
STATUTORY_NIGHT = 8  # 22:00–06:00 within a night shift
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

    def phase_of(self, shift):
        if shift == self.day:
            return DAY
        if shift == self.night:
            return NIGHT
        return OFF1 if shift == self.off[0] else OFF2


def day_plan(d, anchor):
    phases = CYCLE[(d - anchor).days % 4]
    return DayPlan(d, phases[DAY], phases[NIGHT], (phases[OFF1], phases[OFF2]))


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
    worked: int = 0
    night: int = 0
    sunday: int = 0
    holiday: int = 0
    vacation: int = 0
    sick: int = 0
    paid: int = 0

    @property
    def total(self):
        return self.worked + self.vacation + self.sick + self.paid

    @property
    def leave(self):
        return self.vacation + self.sick + self.paid


def shift_stats(plan):
    """Per shift: day/night shifts, hours, statutory night hours, Sunday hours, days off (demo `ht`)."""
    stats = {s: {"day": 0, "night": 0, "shifts": 0, "hours": 0, "night_hours": 0, "sunday": 0, "off": 0} for s in (1, 2, 3, 4)}
    for p in plan:
        sunday = p.date.weekday() == 6
        for s, kind in ((p.day, "day"), (p.night, "night")):
            st = stats[s]
            st[kind] += 1
            st["shifts"] += 1
            st["hours"] += 12
            if kind == "night":
                st["night_hours"] += STATUTORY_NIGHT
            if sunday:
                st["sunday"] += 12
        for s in p.off:
            stats[s]["off"] += 1
    return stats


def employee_month(employee, plan, absences, holidays):
    """Hours of one employee for a month. absences: list of Otsustvo for this employee."""
    row = EmployeeMonth(employee)
    for p in plan:
        d = p.date
        absence = next((a for a in absences if a.od <= d <= a.do), None)
        if absence is not None:
            if is_weekday(d):
                setattr(row, {"GO": "vacation", "B": "sick", "PO": "paid"}[absence.vid],
                        getattr(row, {"GO": "vacation", "B": "sick", "PO": "paid"}[absence.vid]) + LEAVE_HOURS)
            row.cells.append((absence.kratko, f"c-{absence.vid.lower()}", absence.get_vid_display()))
            continue
        phase = p.phase_of(employee.smena_id)
        if phase in (DAY, NIGHT):
            row.worked += 12
            if phase == NIGHT:
                row.night += STATUTORY_NIGHT
            if d.weekday() == 6:
                row.sunday += 12
            hol = holiday_for(employee, holidays.get(d, []))
            if hol is not None:
                row.holiday += 12
            title = ("Денска 07–19" if phase == DAY else "Ноќна 19–07") + (f" · {hol.naziv}" if hol else "")
            row.cells.append((PHASE_CODE[phase], "c-day" if phase == DAY else "c-night", title))
        else:
            row.cells.append(("·", "c-off", "Слободен"))
    return row


def month_report(year, month, smena=None, anchor=None):
    """Monthly matrix for one shift (or all): rows per employee plus totals."""
    from .models import Otsustvo, Postavki, Vraboten

    anchor = anchor or Postavki.current().anchor
    plan = month_plan(year, month, anchor)
    first, last = plan[0].date, plan[-1].date
    holidays = holidays_in(first, last)
    employees = Vraboten.objects.filter(aktiven=True).select_related("smena")
    if smena:
        employees = employees.filter(smena_id=smena)
    absences = {}
    for a in Otsustvo.objects.filter(od__lte=last, do__gte=first, vraboten__in=employees):
        absences.setdefault(a.vraboten_id, []).append(a)
    rows = [employee_month(e, plan, absences.get(e.pk, []), holidays) for e in employees]
    keys = ["worked", "night", "sunday", "holiday", "vacation", "sick", "paid", "total"]
    totals = {k: sum(getattr(r, k) for r in rows) for k in keys}
    return {"plan": plan, "rows": rows, "totals": totals, "holidays": holidays, "stats": shift_stats(plan), "anchor": anchor}


def working_days(start, end):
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
