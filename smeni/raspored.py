"""
Rotation and hours.

The rotation, the day codes and the holiday-per-employee rule are the commander's demo
(reference/commander-demo/app-readable.js: ft / Ct), verified against its code in
tests/test_smeni.py. Two rules were changed on the brigade's decision (2026-11-13):
- hours are counted on the calendar day they are worked (night shift 5 h + 7 h), and
- ГО / ПО are not counted on the employee's public holidays (Labour Relations Act).
Since 2026-11-14 every part of a shift is measured in real local time (clock changes: the night shift
of the last Saturday in October is 13 h, the one of the last Saturday in March 11 h), and each employee
has the app's monthly norm (Mon–Fri without state holidays x 8 h) and the difference to it.
"""

import calendar
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Europe/Skopje")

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
    def leave(self):
        return self.vacation + self.sick + self.paid

    @property
    def difference(self):
        """Above the norm (overtime) when positive, below it when negative."""
        return self.total - self.norm


def real_hours(d, from_hour, to_hour):
    """Hours that really pass between two clock times of date d in Skopje (to_hour 24 = midnight after).
    Differs from to_hour - from_hour only across a clock change (02:00 / 03:00 local)."""
    start = datetime.combine(d, time(from_hour), TZ)
    end = datetime.combine(d + timedelta(days=1), time(0), TZ) if to_hour == 24 else datetime.combine(d, time(to_hour), TZ)
    seconds = (end.astimezone(timezone.utc) - start.astimezone(timezone.utc)).total_seconds()
    return round(seconds / 3600)


def shift_segments(phase, start):
    """Hours of a shift by calendar day (brigade rule, 2026-11-13: hours belong to the day they are worked),
    as [(date, hours, of them 22:00–06:00)]. Day shift 07–19 on its date. Night shift 19–07: 19–24 on the
    start date (22–24 are night hours) and 00–07 on the next date (00–06 are night hours). Normally 5 + 7 h
    with 2 + 6 night hours; across a clock change the 00–07 part is 8 h (October) or 6 h (March)."""
    if phase == DAY:
        return [(start, real_hours(start, 7, 19), 0)]
    nxt = start + timedelta(days=1)
    return [(start, real_hours(start, 19, 24), real_hours(start, 22, 24)),
            (nxt, real_hours(nxt, 0, 7), real_hours(nxt, 0, 6))]


def shift_stats(plan, anchor=None):
    """Per shift: day/night shifts started in the month and hours by calendar day."""
    stats = {s: {"day": 0, "night": 0, "shifts": 0, "hours": 0, "night_hours": 0, "sunday": 0, "off": 0} for s in (1, 2, 3, 4)}
    if not plan:
        return stats
    first, last = plan[0].date, plan[-1].date
    anchor = anchor or plan[0].anchor
    starts = [day_plan(first - timedelta(days=1), anchor)] + list(plan)
    for p in starts:
        in_month = p.date >= first
        for s, phase in ((p.day, DAY), (p.night, NIGHT)):
            st = stats[s]
            if in_month:
                st["day" if phase == DAY else "night"] += 1
                st["shifts"] += 1
            for d, hours, night in shift_segments(phase, p.date):
                if first <= d <= last:
                    st["hours"] += hours
                    st["night_hours"] += night
                    if d.weekday() == 6:
                        st["sunday"] += hours
        if in_month:
            for s in p.off:
                stats[s]["off"] += 1
    return stats


LEAVE_FIELD = {"GO": "vacation", "B": "sick", "PO": "paid"}
# Labour Relations Act: public holidays (and Saturdays, Sundays) are not leave days for annual leave;
# the same is applied to paid leave. Sick leave keeps 8 h per weekday.
LEAVE_SKIPS_HOLIDAYS = {"GO", "PO"}


def employee_month(employee, plan, absences, holidays, anchor=None):
    """Hours of one employee for a month, by calendar day. absences: Otsustvo list of this employee."""
    row = EmployeeMonth(employee)
    if not plan:
        return row
    first, last = plan[0].date, plan[-1].date
    anchor = anchor or plan[0].anchor

    def absence_on(d):
        return next((a for a in absences if a.od <= d <= a.do), None)

    def add_hours(phase, start):
        for d, hours, night in shift_segments(phase, start):
            if not first <= d <= last:
                continue
            row.worked += hours
            row.night += night
            if d.weekday() == 6:
                row.sunday += hours
            if holiday_for(employee, holidays.get(d, [])) is not None:
                row.holiday += hours

    # Night shift that started on the last day of the previous month: its 00–07 part is in this month.
    before = first - timedelta(days=1)
    if day_plan(before, anchor).phase_of(employee.smena_id) == NIGHT and absence_on(before) is None:
        add_hours(NIGHT, before)

    for p in plan:
        d = p.date
        absence = absence_on(d)
        hol = holiday_for(employee, holidays.get(d, []))
        # Norm as in the commander's app (`ne`): Mon–Fri without state holidays, x 8 h, the same for everyone.
        if is_weekday(d) and not any(h.vid == "state" for h in holidays.get(d, [])):
            row.norm += LEAVE_HOURS
        if absence is not None:
            counts = is_weekday(d) and not (absence.vid in LEAVE_SKIPS_HOLIDAYS and hol is not None)
            if counts:
                field_name = LEAVE_FIELD[absence.vid]
                setattr(row, field_name, getattr(row, field_name) + LEAVE_HOURS)
                row.cells.append((absence.kratko, f"c-{absence.vid.lower()}", absence.get_vid_display()))
            else:
                why = hol.naziv if hol is not None else "викенд"
                row.cells.append((absence.kratko, f"c-{absence.vid.lower()} c-free",
                                  f"{absence.get_vid_display()} · не се брои ({why})"))
            continue
        phase = p.phase_of(employee.smena_id)
        if phase in (DAY, NIGHT):
            add_hours(phase, d)
            title = ("Денска 07–19" if phase == DAY else "Ноќна 19–07") + (f" · {hol.naziv}" if hol else "")
            row.cells.append((PHASE_CODE[phase], "c-day" if phase == DAY else "c-night", title))
        else:
            row.cells.append(("·", "c-off", "Слободен" + (f" · {hol.naziv}" if hol else "")))
    return row


def month_report(year, month, smena=None, anchor=None):
    """Monthly matrix for one shift (or all): rows per employee plus totals."""
    from .models import Otsustvo, Postavki, Vraboten

    anchor = anchor or Postavki.current().anchor
    plan = month_plan(year, month, anchor)
    first, last = plan[0].date, plan[-1].date
    # One day either side: night shifts crossing the month boundary.
    holidays = holidays_in(first - timedelta(days=1), last + timedelta(days=1))
    employees = Vraboten.objects.filter(aktiven=True).select_related("smena")
    if smena:
        employees = employees.filter(smena_id=smena)
    absences = {}
    for a in Otsustvo.objects.filter(od__lte=last, do__gte=first - timedelta(days=1), vraboten__in=employees):
        absences.setdefault(a.vraboten_id, []).append(a)
    rows = [employee_month(e, plan, absences.get(e.pk, []), holidays, anchor) for e in employees]
    keys = ["worked", "day", "night", "sunday", "holiday", "vacation", "sick", "paid", "total", "norm", "difference"]
    totals = {k: sum(getattr(r, k) for r in rows) for k in keys}
    return {"plan": plan, "rows": rows, "totals": totals, "holidays": holidays, "stats": shift_stats(plan, anchor),
            "anchor": anchor}


def leave_days(employee, vid, start, end, holidays=None):
    """Days of leave that count: weekdays, minus the employee's holidays for ГО / ПО."""
    if holidays is None:
        holidays = holidays_in(start, end)
    n, d = 0, start
    while d <= end:
        if is_weekday(d) and not (vid in LEAVE_SKIPS_HOLIDAYS and holiday_for(employee, holidays.get(d, [])) is not None):
            n += 1
        d += timedelta(days=1)
    return n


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
