from django.db import models


class Statistika(models.Model):
    """No table: only carries the permission to see the statistics screens."""

    class Meta:
        managed = False
        default_permissions = ()
        permissions = [("view_statistika", "Може да ги гледа статистиките и да извезува во Excel")]
