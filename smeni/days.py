"""Setting one day of one employee from the hours table: a shift (D / N / OFF) or leave (GO / B / PO).

Leave is kept as an ordinary absence (Otsustvo), joined with the same kind of leave on the days next to it, so the
"Отсуства" list stays the one place for all leave. A shift that equals the schedule removes the change."""

from datetime import timedelta

from django.db import transaction

from . import raspored
from .models import IzmenaDen, Otsustvo, Postavki

SHIFT_VALUES = {"D", "N", "OFF"}
LEAVE_VALUES = {"GO", "B", "PO"}
CHOICES = [("D", "Д", "Денска 07–19"), ("N", "Н", "Ноќна 19–07"), ("OFF", "·", "Слободен"),
           ("GO", "ГО", "Годишен одмор"), ("B", "Б", "Боледување"), ("PO", "ПО", "Платено отсуство")]
DAY = timedelta(days=1)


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
    _free_day(employee, d)
    IzmenaDen.objects.filter(vraboten=employee, datum=d).delete()
    if value in SHIFT_VALUES:
        planned = raspored.day_plan(d, Postavki.current().anchor).phase_of(employee.smena_id)
        planned = {raspored.DAY: "D", raspored.NIGHT: "N"}.get(planned, "OFF")
        if value != planned:
            IzmenaDen.objects.create(vraboten=employee, datum=d, vid=value, created_by=user)
        return
    # Leave: join the same kind of leave that ends the day before and / or starts the day after.
    before = Otsustvo.objects.filter(vraboten=employee, vid=value, do=d - DAY).first()
    after = Otsustvo.objects.filter(vraboten=employee, vid=value, od=d + DAY).first()
    if before and after:
        before.do = after.do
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

