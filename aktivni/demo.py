"""Made-up fires for the demo site, so the map can be tried without entering anything."""

from django.utils import timezone

from codebooks.models import Opstina

from .duty import on_duty
from .models import AktivenPozar

DEMO_FIRES = [
    # minutes ago reported, localised, extinguished; place; municipality; kind; description; shift, firefighters, vehicles
    (35, None, None, (41.99235, 21.42412), "ул. Македонија 11", 8, "objekt",
     "ДЕМО: пожар во стан на трет кат, чад во скалите. Станарите се евакуирани.", 7, "АЦ-1, АЛ-1"),
    (80, 50, None, (41.98021, 21.47460), "бул. Јане Сандански 70", 1, "vozilo",
     "ДЕМО: запален патнички автомобил на паркинг.", 4, "АЦ-3"),
    (300, 240, 200, (42.06810, 21.38095), "Скопска Црна Гора, над Чучер", 17, "otvoren",
     "ДЕМО: пожар на трева и ниска вегетација, околу 2 ха.", 12, "АЦ-2, АЦ-5, теренско возило"),
]


def create_demo_fires():
    """Only on an empty table, so fires added or closed by testers are left alone."""
    if AktivenPozar.objects.exists():
        return
    now = timezone.now()
    ago = lambda m: None if m is None else now - timezone.timedelta(minutes=m)  # noqa: E731
    for reported, localised, extinguished, (lat, lng), address, opstina, kind, text, people, vehicles in DEMO_FIRES:
        duty = on_duty(ago(reported))
        AktivenPozar.objects.create(
            opis=text, vid=kind, adresa=address, opstina=Opstina.objects.filter(sifra=opstina).first(),
            lat=lat, lng=lng, prijaven=ago(reported), lokaliziran=ago(localised), likvidiran=ago(extinguished),
            smena_id=duty["smena"], rakovodi=duty["rakovodi"], pozarnikari=people, vozila=vehicles,
        )
