"""Made-up vehicles and trips for the demo site."""

from datetime import timedelta

from django.utils import timezone

from aktivni.duty import on_duty
from aktivni.models import AktivenPozar

from . import pozari
from .models import Izlez, Vozilo

VEHICLES = [("Стара 3та", "цистерна"), ("ДЕМО Автоскала", "автоскала"), ("ДЕМО Комбе", "комбе")]
# vehicle, days ago, hour of leaving, minutes out, purpose, km
TRIPS = [(0, 2, 9, 95, "pozar", 14), (0, 5, 22, 210, "pozar", 31), (1, 3, 11, 60, "vezba", 6), (1, 9, 15, 135, "pozar", 18),
         (2, 1, 8, 40, "servis", 12), (2, 6, 13, 180, "obezbeduvanje", 9)]


def create_demo_vehicles():
    """Only on an empty list, so what testers enter is left alone."""
    if Vozilo.objects.exists():
        return
    cars = [Vozilo.objects.create(ime=name, tip=kind) for name, kind in VEHICLES]
    today = timezone.localtime().replace(minute=10, second=0, microsecond=0)
    for car, days, hour, minutes, purpose, km in TRIPS:
        left = (today - timedelta(days=days)).replace(hour=hour)
        Izlez.objects.create(vozilo=cars[car], trgna=left, vrati=left + timedelta(minutes=minutes), namena=purpose,
                             smena_id=on_duty(left)["smena"], km_pocetok=10000, km_kraj=10000 + km)
    for fire in AktivenPozar.objects.filter(likvidiran__isnull=True).exclude(vozila=""):
        pozari.follow(fire, None)
