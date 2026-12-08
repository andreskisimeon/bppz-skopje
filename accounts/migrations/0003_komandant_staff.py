from django.db import migrations


def commandants_are_staff(apps, schema_editor):
    # The Commandant role includes the activity log, which opens in the admin (needs is_staff).
    apps.get_model("accounts", "User").objects.filter(groups__name="Командант").update(is_staff=True)


class Migration(migrations.Migration):

    dependencies = [
        ("accounts", "0002_user_smena"),
        ("auth", "0012_alter_user_first_name_max_length"),
    ]

    operations = [migrations.RunPython(commandants_are_staff, migrations.RunPython.noop)]
