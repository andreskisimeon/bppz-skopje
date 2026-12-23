"""
Fires fill in the vehicle log. The names typed under "Возила" on a fire stay free text; a name that is in the list of
vehicles gets a trip from the time the fire was reported. The return is entered by a person: nobody else knows it.
"""

from django.db import IntegrityError, transaction
from django.db.models import Q

from .models import Izlez, Vozilo, same_name


def _registered():
    return {same_name(v.ime): v for v in Vozilo.objects.filter(aktivno=True)}


def _untouched(fire):
    """Trips of the fire still open and without anything a person added."""
    return fire.izlezi.filter(vrati__isnull=True, km_pocetok__isnull=True, motocasovi__isnull=True, vozac="", zabeleska="")


def snapshot(fire):
    return {"prijaven": fire.prijaven, "smena_id": fire.smena_id, "vozila": {same_name(n) for n in fire.vozila_list}}


def follow(fire, user, old=None):
    """After a fire is saved. `old`: snapshot() before the change. Only names added or taken off in this change count,
    so trips entered or deleted by hand stay as they are. Returns the vehicles that could not be logged because the
    trip would overlap another one (usually an earlier return that was never entered)."""
    if old and (old["prijaven"] != fire.prijaven or old["smena_id"] != fire.smena_id):
        # The fire's time or shift was corrected: trips that were filled in from it follow.
        for trip in _untouched(fire).filter(trgna=old["prijaven"]).filter(
                Q(smena_id=old["smena_id"]) if old["smena_id"] else Q(smena__isnull=True)):
            trip.trgna, trip.smena_id = fire.prijaven, fire.smena_id
            _save(trip)
    typed, before = {same_name(n) for n in fire.vozila_list}, old["vozila"] if old else set()
    for trip in _untouched(fire).select_related("vozilo"):
        if same_name(trip.vozilo.ime) in before - typed:  # taken off the fire: it did not go
            trip.delete()
    have = set(fire.izlezi.values_list("vozilo_id", flat=True))
    known, overlap = _registered(), []
    for name in sorted(typed - before):
        v = known.get(name)
        if v is None or v.pk in have:
            continue
        if not _save(Izlez(vozilo=v, trgna=fire.prijaven, pozar=fire, smena_id=fire.smena_id, created_by=user)):
            overlap.append(v)
    return overlap


def drop_untouched(fire):
    """Before a fire is deleted (entered by mistake): its trips that nobody completed go with it."""
    for trip in _untouched(fire).select_related("vozilo"):
        trip.delete()


def _save(trip):
    try:
        with transaction.atomic():
            trip.save()
        return True
    except IntegrityError:  # overlaps another trip of the vehicle
        return False


def on_fire(fire):
    """For the fire's page: [{name, vozilo or None, trip or None}] for every name typed, then trips logged by hand."""
    trips = {t.vozilo_id: t for t in fire.izlezi.select_related("vozilo").order_by("-trgna")}
    known, rows, shown = _registered(), [], set()
    for name in fire.vozila_list:
        v = known.get(same_name(name)) or next((t.vozilo for t in trips.values() if same_name(t.vozilo.ime) == same_name(name)), None)
        rows.append({"ime": name, "vozilo": v, "izlez": trips.get(v.pk) if v else None})
        if v:
            shown.add(v.pk)
    rows += [{"ime": t.vozilo.ime, "vozilo": t.vozilo, "izlez": t} for t in trips.values() if t.vozilo_id not in shown]
    return rows
