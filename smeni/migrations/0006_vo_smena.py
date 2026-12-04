import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("smeni", "0005_zamena"),
    ]

    operations = [
        migrations.CreateModel(
            name="VoSmena",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("od", models.DateField(verbose_name="во смената од")),
                (
                    "smena",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.PROTECT, related_name="+", to="smeni.smena",
                        verbose_name="смена",
                    ),
                ),
                (
                    "vraboten",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE, related_name="smeni_od", to="smeni.vraboten",
                        verbose_name="вработен",
                    ),
                ),
            ],
            options={
                "verbose_name": "смена на вработен од датум",
                "verbose_name_plural": "смени на вработени по датум",
                "ordering": ["vraboten", "od"],
                "constraints": [models.UniqueConstraint(fields=("vraboten", "od"), name="vo_smena_eden_datum")],
            },
        ),
    ]
