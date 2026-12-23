"""Setting one day of one employee from the hours table: a shift (D / N / OFF) or leave (GO / B / PO).

Leave is kept as an ordinary absence (Otsustvo), joined with the same kind of leave on the days next to it, so the
"Отсуства" list stays the one place for all leave. A shift that equals the schedule removes the change."""

from datetime import date, timedelta

from django.db import transaction

from . import raspored
from .models import IzmenaDen, Otsustvo, Postavki, VoSmena, Vraboten

SHIFT_VALUES = {"D", "N", "OFF"}
LEAVE_VALUES = {"GO", "B", "PO"}
CHOICES = [("D", "Д", "Денска 07–19"), ("N", "Н", "Ноќна 19–07"), ("OFF", "·", "Слободен"),
           ("GO", "ГО", "Годишен одмор"), ("B", "Б", "Боледување"), ("PO", "ПО", "Платено отсуство")]
DAY = timedelta(days=1)
OD_POCETOK = date(2000, 1, 1)  # "since always": the shift an employee had before their first recorded change


def _free_day(employee, d):
    """Take day d out of any absence of the employee (shortening or splitting it)."""
    a = Otsustvo.objects.select_for_update().filter(vraboten=employee, od__lte=d, do__gte=d).first()
    if a is None:
        return
    if a.od == a.do:
        a.delete()
    elif a.od == d:
        a.od = d + DAY
        a.save()
    elif a.do == d:
        a.do = d - DAY
        a.save()
    else:
        tail_end = a.do
        a.do = d - DAY
        a.save()
        Otsustvo.objects.create(vraboten=employee, vid=a.vid, od=d + DAY, do=tail_end, zabeleska=a.zabeleska,
                                created_by=a.created_by)


@transaction.atomic
def set_day(employee, d, value, user=None):
    if value not in SHIFT_VALUES | LEAVE_VALUES:
        raise ValueError(value)
    if not raspored.FIRST_DAY <= d <= raspored.LAST_DAY:
        raise ValueError(d)
    # One change of a person at a time: a double click must not write the same day twice (a database error).
    Vraboten.objects.select_for_update().order_by().get(pk=employee.pk)
    _free_day(employee, d)
    IzmenaDen.objects.filter(vraboten=employee, datum=d).delete()
    if value in SHIFT_VALUES:
        planned = raspored.day_plan(d, Postavki.current().anchor).phase_of(raspored.shift_on(employee, d))
        planned = {raspored.DAY: "D", raspored.NIGHT: "N"}.get(planned, "OFF")
        if value != planned:
            IzmenaDen.objects.create(vraboten=employee, datum=d, vid=value, created_by=user)
        return
    # Leave: join the same kind of leave that ends the day before and / or starts the day after.
    before = Otsustvo.objects.filter(vraboten=employee, vid=value, do=d - DAY).first()
    after = Otsustvo.objects.filter(vraboten=employee, vid=value, od=d + DAY).first()
    if before and after:
        before.do = after.do
        if after.zabeleska and after.zabeleska not in before.zabeleska:  # two different decisions: keep both notes
            before.zabeleska = "; ".join(filter(None, [before.zabeleska, after.zabeleska]))[:255]
        after.delete()
        before.save()
    elif before:
        before.do = d
        before.save()
    elif after:
        after.od = d
        after.save()
    else:
        Otsustvo.objects.create(vraboten=employee, vid=value, od=d, do=d, created_by=user)


def value_on(employee, d):
    """What an employee does on day d: GO / B / PO (absence), else the day change, else the schedule (D / N / OFF)."""
    a = Otsustvo.objects.filter(vraboten=employee, od__lte=d, do__gte=d).first()
    if a is not None:
        return a.vid
    change = IzmenaDen.objects.filter(vraboten=employee, datum=d).first()
    if change is not None:
        return change.vid
    planned = raspored.day_plan(d, Postavki.current().anchor).phase_of(raspored.shift_on(employee, d))
    return {raspored.DAY: "D", raspored.NIGHT: "N"}.get(planned, "OFF")


class SwapError(ValueError):
    pass


@transaction.atomic
def swap(first, second, vid, d, reason, user=None):
    """Record a swap and apply it. One day: each takes the other's shift on d. For good: the shifts are exchanged."""
    from django.utils import timezone

    from .models import Zamena

    if first.pk == second.pk:
        raise SwapError("Изберете двајца различни вработени.")
    # Lock both people, so a double click or two users at once cannot run the same swap twice (and undo it).
    # order_by(): the default order joins the shift table, which FOR UPDATE refuses for staff without a shift.
    list(Vraboten.objects.select_for_update().filter(pk__in=[first.pk, second.pk]).order_by("pk"))
    if Zamena.objects.filter(prv=first, vtor=second, vid=vid, datum=d,
                             created_at__gte=timezone.now() - timedelta(minutes=2)).exists():
        raise SwapError("Оваа замена е штотуку зачувана (двоен клик?). Проверете го списокот подолу.")
    if vid == Zamena.Vid.TRAJNA:
        if d > timezone.localdate():
            raise SwapError("Трајна замена може да важи од денес или од минат датум.")
        a, b = raspored.shift_on(first, d), raspored.shift_on(second, d)
        if a == b:
            raise SwapError("Двајцата се во иста смена: нема што да се замени.")
        z = Zamena.objects.create(prv=first, vtor=second, vid=vid, datum=d, pricina=reason, created_by=user,
                                  smena_prv=a, smena_vtor=b)
        set_shift(first, b, d)
        set_shift(second, a, d)
        return z
    va, vb = value_on(first, d), value_on(second, d)
    if va in LEAVE_VALUES or vb in LEAVE_VALUES:
        raise SwapError("Еден од двајцата е на отсуство тој ден: прво променете го отсуството.")
    if va == vb:
        raise SwapError("Двајцата тој ден се во иста смена (или двајцата се слободни): нема што да се замени.")
    z = Zamena.objects.create(prv=first, vtor=second, vid=vid, datum=d, pricina=reason, created_by=user,
                              smena_prv=raspored.shift_on(first, d), smena_vtor=raspored.shift_on(second, d))
    set_day(first, d, vb, user)
    set_day(second, d, va, user)
    return z


@transaction.atomic
def set_shift(employee, smena_id, od):
    """The employee is in shift smena_id (None = no shift) from date od; days before od keep their shift.
    employee.smena_id must still be the shift before this change."""
    if not VoSmena.objects.filter(vraboten=employee).exists():
        VoSmena.objects.create(vraboten=employee, od=OD_POCETOK, smena_id=employee.smena_id)
    VoSmena.objects.filter(vraboten=employee, od__gt=od).delete()  # "from od on": later changes are replaced
    VoSmena.objects.update_or_create(vraboten=employee, od=od, defaults={"smena_id": smena_id})
    # The current shift (lists, permissions) is the latest one, also when od is in the future.
    employee.smena_id = VoSmena.objects.filter(vraboten=employee).latest("od").smena_id
    employee.save(update_fields=["smena"])  # save() so the audit log records the change


def day_roster(d, shifts):
    """Who works the day and the night shift of day d and who is absent, for the employees of `shifts`."""
    plan = raspored.day_plan(d, Postavki.current().anchor)
    staff = list(Vraboten.objects.filter(aktiven=True).select_related("smena"))
    history = raspored.shift_history([e.pk for e in staff])
    on_day = {e.pk: raspored.shift_on(e, d, history.get(e.pk, [])) for e in staff}
    staff = [e for e in staff if on_day[e.pk] in shifts]
    absent = {a.vraboten_id: a for a in Otsustvo.objects.filter(vraboten__in=staff, od__lte=d, do__gte=d)}
    changes = {c.vraboten_id: c.vid for c in IzmenaDen.objects.filter(vraboten__in=staff, datum=d)}
    day, night, away, free = [], [], [], []
    for e in staff:
        if e.pk in absent:
            away.append((e, absent[e.pk]))
            continue
        phase = plan.phase_of(on_day[e.pk])
        value = changes.get(e.pk, {raspored.DAY: "D", raspored.NIGHT: "N"}.get(phase, "OFF"))
        {"D": day, "N": night}.get(value, free).append((e, e.pk in changes))
    return {"plan": plan, "day": day, "night": night, "away": away, "free": free}
