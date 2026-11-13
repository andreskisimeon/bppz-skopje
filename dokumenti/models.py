"""
Files attached to a sheet (scans, photos, records): replaces tbl_Dokument.

The file lives under settings.DOCUMENTS_ROOT (outside the web root) and is only
served through a view that checks permissions. The path is stored relative to
that root, in the same layout as Access: <year>/<no>/ for P-1, P2/<year>/<no>/ for P-2.
"""

from django.conf import settings
from django.db import models
from django.db.models import Q

from codebooks.models import TipDokument

SCAN_P1 = 1  # lkp_TipDokument: "Скениран лист П-1"
SCAN_P2 = 6  # "Скениран лист П-2"


class Dokument(models.Model):
    pozar = models.ForeignKey(
        "p1.Pozar", verbose_name="лист П-1", on_delete=models.CASCADE, null=True, blank=True,
        related_name="dokumenti", db_column="pozarid",
    )
    # A P-2 foreign key is added in phase 2; the check below then becomes "exactly one".
    tip = models.ForeignKey(
        TipDokument, verbose_name="вид", on_delete=models.PROTECT, null=True, blank=True,
        db_column="tipdokumentsifra", related_name="+",
    )
    opis = models.CharField("опис", max_length=255, blank=True)
    ime_datoteka = models.CharField("име на датотека", max_length=255)
    pateka = models.CharField("патека", max_length=500, unique=True, help_text="Релативно во папката за документи")
    golemina = models.PositiveBigIntegerField("големина (бајти)", default=0)
    content_type = models.CharField("вид на содржина", max_length=100, blank=True)
    sha256 = models.CharField(max_length=64, blank=True)
    created_at = models.DateTimeField("внесено на", auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name="внесено од", on_delete=models.PROTECT, null=True, blank=True, related_name="+"
    )

    class Meta:
        db_table = "tbl_dokument"
        verbose_name = "документ"
        verbose_name_plural = "документи"
        ordering = ["created_at", "id"]
        constraints = [
            models.CheckConstraint(condition=Q(pozar__isnull=False), name="dokument_belongs_to_sheet"),
        ]

    def __str__(self):
        return self.ime_datoteka

    @property
    def sheet(self):
        return self.pozar

    @property
    def is_image(self):
        return self.content_type.startswith("image/")
