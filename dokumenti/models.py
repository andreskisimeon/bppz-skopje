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
    pozar2 = models.ForeignKey(
        "p2.Pozar2", verbose_name="лист П-2", on_delete=models.CASCADE, null=True, blank=True,
        related_name="dokumenti", db_column="p2id",
    )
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
            models.CheckConstraint(
                condition=Q(pozar__isnull=False, pozar2__isnull=True) | Q(pozar__isnull=True, pozar2__isnull=False),
                name="dokument_exactly_one_sheet",
                violation_error_message="Документот мора да припаѓа на точно еден лист (П-1 или П-2).",
            ),
        ]

    def __str__(self):
        return self.ime_datoteka

    @property
    def sheet(self):
        return self.pozar or self.pozar2

    @property
    def sheet_app(self):
        return "p1" if self.pozar_id else "p2"

    def sheet_url(self):
        from django.urls import reverse

        return reverse(f"{self.sheet_app}:uredi", args=[self.sheet.pk])

    @property
    def is_image(self):
        return self.content_type.startswith("image/")


class SodrzinaDokument(models.Model):
    """Copy of a file's bytes in the database (settings.DOCUMENTS_IN_DATABASE).

    For hosting whose disk is wiped on every restart (the free Render demo): the file on disk is
    restored from here when it is opened. Keyed by Dokument.pateka.
    """

    pateka = models.CharField("патека", max_length=500, unique=True)
    sodrzina = models.BinaryField("содржина")

    class Meta:
        db_table = "tbl_dokument_sodrzina"
        verbose_name = "содржина на документ"
        verbose_name_plural = "содржини на документи"
        default_permissions = ()

    def __str__(self):
        return self.pateka
