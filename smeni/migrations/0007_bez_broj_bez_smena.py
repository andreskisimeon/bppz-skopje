import django.db.models.deletion
from django.db import migrations, models


def blank_to_null(apps, schema_editor):
    apps.get_model("smeni", "Vraboten").objects.filter(sluzben_broj="").update(sluzben_broj=None)


class Migration(migrations.Migration):

    dependencies = [
        ("smeni", "0006_vo_smena"),
    ]

    operations = [
        migrations.AlterField(
            model_name="vraboten",
            name="sluzben_broj",
            field=models.CharField(blank=True, max_length=20, null=True, unique=True, verbose_name="службен број"),
        ),
        migrations.RunPython(blank_to_null, migrations.RunPython.noop),
        migrations.AlterField(
            model_name="vraboten",
            name="smena",
            field=models.ForeignKey(
                blank=True, help_text="Празно = не работи во смени (нема распоред и часови).", null=True,
                on_delete=django.db.models.deletion.PROTECT, related_name="vraboteni", to="smeni.smena",
                verbose_name="смена",
            ),
        ),
        migrations.AlterField(
            model_name="vosmena",
            name="smena",
            field=models.ForeignKey(
                blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="smeni.smena",
                verbose_name="смена",
            ),
        ),
    ]
