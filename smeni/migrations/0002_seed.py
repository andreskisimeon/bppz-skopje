from datetime import date

from django.db import migrations


def seed(apps, schema_editor):
    from smeni.seed import HOLIDAYS, SHIFT_NAMES

    Smena = apps.get_model("smeni", "Smena")
    Postavki = apps.get_model("smeni", "Postavki")
    Praznik = apps.get_model("smeni", "Praznik")
    for i, name in enumerate(SHIFT_NAMES, start=1):
        Smena.objects.get_or_create(broj=i, defaults={"naziv": name})
    if not Postavki.objects.exists():
        Postavki.objects.create(anchor=date(2027, 1, 1))  # as in the commander's demo
    if not Praznik.objects.exists():
        Praznik.objects.bulk_create(Praznik(**h) for h in HOLIDAYS)


class Migration(migrations.Migration):
    dependencies = [("smeni", "0001_initial")]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
