from django.db import migrations, models


def numbers_to_text(apps, schema_editor):
    # A number entered before (e.g. 2) stays as "2"; empty stays empty.
    apps.get_model("aktivni", "AktivenPozar").objects.filter(vozila__isnull=True).update(vozila="")


class Migration(migrations.Migration):
    dependencies = [("aktivni", "0001_initial")]

    operations = [
        migrations.AlterField("aktivenpozar", "vozila", models.CharField("возила", max_length=255, null=True, blank=True)),
        migrations.RunPython(numbers_to_text, migrations.RunPython.noop),
        migrations.AlterField("aktivenpozar", "vozila", models.CharField("возила", max_length=255, blank=True)),
    ]
