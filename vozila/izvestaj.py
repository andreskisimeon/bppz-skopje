"""Working hours of the vehicles for a period: per vehicle, per month, per purpose, and every trip."""

from calendar import monthrange
from datetime import date, datetime, time, timedelta

from django.utils import timezone

from .models import Izlez, Vozilo


def this_month():
    today = timezone.localdate()
    return today.replace(day=1), today.replace(day=monthrange(today.year, today.month)[1])


def day_limits(od, do):
    """From the start of the first day to the end of the last one, local time."""
    return (timezone.make_aware(datetime.combine(od, time.min)),
            timezone.make_aware(datetime.combine(do + timedelta(days=1), time.min)))


def trips(od, do, vozilo=None, namena=None):
    """Trips that LEFT from the first to the last day of the period, both included, oldest first."""
    start, end = day_limits(od, do)
    qs = Izlez.objects.filter(trgna__gte=start, trgna__lt=end).select_related("vozilo", "smena", "pozar", "pozar__opstina")
    if vozilo:
        qs = qs.filter(vozilo=vozilo)
    if namena:
        qs = qs.filter(namena=namena)
    return qs.order_by("trgna", "id")


class Row:
    def __init__(self, vozilo=None):
        self.vozilo = vozilo
        self.izlezi = self.nadvor = self.km = 0
        self.vreme = self.pozar = self.drugo = timedelta()
        self.motocasovi = 0
        self.meseci = {}  # date(year, month, 1) -> timedelta
        self.nameni = {}  # purpose -> timedelta
        self.proveri = 0

    def add(self, t):
        self.izlezi += 1
        self.proveri += t.proveri
        self.km += t.km or 0
        self.motocasovi += t.motocasovi or 0
        if t.traenje is None:
            self.nadvor += 1  # still out: counted as a trip, no hours until the return is entered
            return
        self.vreme += t.traenje
        if t.namena == Izlez.Namena.POZAR:
            self.pozar += t.traenje
        else:
            self.drugo += t.traenje
        month = timezone.localtime(t.trgna).date().replace(day=1)
        self.meseci[month] = self.meseci.get(month, timedelta()) + t.traenje
        self.nameni[t.namena] = self.nameni.get(t.namena, timedelta()) + t.traenje


def report(od, do, vozilo=None, namena=None):
    """Rows for every vehicle in use (also with no trips) and for retired ones that have trips in the period."""
    rows = {v.pk: Row(v) for v in Vozilo.objects.filter(aktivno=True)} if not vozilo else {vozilo.pk: Row(vozilo)}
    total, listed = Row(), list(trips(od, do, vozilo, namena))
    for t in listed:
        rows.setdefault(t.vozilo_id, Row(t.vozilo)).add(t)
        total.add(t)
    return {"rows": sorted(rows.values(), key=lambda r: r.vozilo.ime.casefold()), "total": total, "trips": listed}


def hours(delta):
    """Hours as a decimal number, for Excel: 3 h 30 min is 3.5."""
    return round(delta.total_seconds() / 3600, 2)


def months(od, do):
    out, m = [], date(od.year, od.month, 1)
    while m <= do:
        out.append(m)
        m = (m + timedelta(days=32)).replace(day=1)
    return out
