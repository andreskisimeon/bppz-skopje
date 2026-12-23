from django.conf import settings
from django.db import models


class Prasanje(models.Model):
    """One question to the assistant and its answer. Kept KEEP_DAYS (asistent/razgovor.py), seen only by who asked."""

    class Status(models.TextChoices):
        CEKA = "ceka", "Се подготвува"
        GOTOVO = "gotovo", "Одговорено"
        GRESKA = "greska", "Грешка"

    user = models.ForeignKey(settings.AUTH_USER_MODEL, verbose_name="корисник", on_delete=models.CASCADE, related_name="+")
    prvo = models.ForeignKey("self", verbose_name="прво прашање во разговорот", on_delete=models.CASCADE, null=True,
                             blank=True, related_name="sledni")
    tekst = models.TextField("прашање")
    tekst_praten = models.TextField("прашањето како што е испратено", blank=True)  # staff as codes (asistent/maska.py)
    odgovor = models.TextField("одговор", blank=True)  # as it came, with the codes; names are put in when shown
    status = models.CharField("состојба", max_length=10, choices=Status.choices, default=Status.CEKA)
    izvori = models.JSONField("погледнати податоци", default=list, blank=True)
    excel = models.JSONField("Excel датотеки", default=list, blank=True)  # what to export; made when downloaded
    cena_usd = models.DecimalField("цена (USD)", max_digits=9, decimal_places=5, default=0)
    created_at = models.DateTimeField("прашано", auto_now_add=True, db_index=True)
    odgovoreno = models.DateTimeField("одговорено", null=True, blank=True)

    class Meta:
        verbose_name = "прашање до асистентот"
        verbose_name_plural = "прашања до асистентот"
        ordering = ["id"]
        permissions = [("koristi", "Може да го користи асистентот")]

    def __str__(self):
        return f"Прашање {self.pk}"
