"""
The parts of the P-1 and P-2 sheet pages that work the same for both: delete, print, PDF, PDF of the list,
uploading scans and the documents tab of the Excel export. Each app passes its Kind; the permission checks
stay on the app's views (they differ per app). Forms, tables and print layouts stay in the apps.
"""

from dataclasses import dataclass
from typing import Callable

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from audit.log import log
from audit.models import AuditEntry
from core.pdf import render_pdf


@dataclass
class Kind:
    app: str                      # "p1" / "p2": URL namespace, template folder, permission app label
    model: type
    label: str                    # "П-1" / "П-2"
    sheet_field: str              # Dokument field pointing to the sheet: "pozar" / "pozar2"
    folder: str                   # folder prefix of the scans: "" / "P2"
    scan_tip: int                 # default document type for a scan
    docs_tab: str                 # form tab with the documents
    print_context: Callable       # sheet -> template context
    filtered: Callable            # request -> (queryset of the list filter, params)
    pdf_max: int                  # sheets in one PDF of the list: about a minute's work, the server stops at two

    @property
    def file_prefix(self):
        return self.app.upper()

    def queryset(self):
        return self.model.objects.select_related(*fk_fields(self.model))


def fk_fields(model):
    return [f.name for f in model._meta.concrete_fields if f.is_relation]


def delete(request, pk, kind):
    from dokumenti import storage

    sheet = get_object_or_404(kind.model, pk=pk)
    if request.method == "POST":
        name = str(sheet)
        paths = [d.pateka for d in sheet.dokumenti.all()]
        with transaction.atomic():
            sheet.delete()
        for p in paths:
            storage.delete(p)
        messages.success(request, f"Избришан е {name}.")
        return redirect(f"{kind.app}:lista")
    return render(request, f"{kind.app}/izbrisi.html", {"sheet": sheet, "n_dok": sheet.dokumenti.count()})


def print_page(request, pk, kind):
    sheet = get_object_or_404(kind.queryset(), pk=pk)
    log(AuditEntry.Action.VIEW, sheet, changes={"pecatenje": "html"})
    return render(request, f"{kind.app}/pecati.html", kind.print_context(sheet))


def pdf(request, pk, kind):
    sheet = get_object_or_404(kind.queryset(), pk=pk)
    log(AuditEntry.Action.EXPORT, sheet, changes={"pecatenje": "pdf"})
    response = HttpResponse(render_pdf(f"{kind.app}/pecati.html", kind.print_context(sheet), request),
                            content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{kind.file_prefix}_{sheet.godina}_{sheet.reden_broj}.pdf"'
    return response


def pdf_list(request, kind):
    """All sheets of the current list filter in one PDF (at most kind.pdf_max)."""
    qs, _ = kind.filtered(request)
    n = qs.count()
    if n == 0 or n > kind.pdf_max:
        messages.error(request, "Нема листови за печатење." if n == 0 else
                       f"Избрани се {n} листа. Во еден PDF може најмногу {kind.pdf_max}: стеснете го пребарувањето "
                       f"(на пр. „Настанал од – до“ за една недела).")
        return redirect(f"{reverse(kind.app + ':lista')}?{request.GET.urlencode()}")
    sheets = list(qs.order_by("godina", "reden_broj").select_related(*fk_fields(kind.model)))
    log(AuditEntry.Action.EXPORT, None, changes={"pecatenje": "pdf", f"listovi_{kind.app}": [s.broj for s in sheets]})
    context = {"sheets": [kind.print_context(s) for s in sheets], "printed_at": timezone.localtime()}
    response = HttpResponse(render_pdf(f"{kind.app}/pecati_lista.html", context, request), content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="{kind.file_prefix}_listovi_{len(sheets)}.pdf"'
    return response


def upload(request, pk, kind):
    """Attach scans. Needs dokumenti.add_dokument (checked by the app view) and the right to see the sheet."""
    from dokumenti.forms import DokumentUploadForm
    from dokumenti.upload import handle_upload

    sheet = get_object_or_404(kind.model, pk=pk)
    if not request.user.has_perm(f"{kind.app}.view_{kind.model._meta.model_name}"):
        raise PermissionDenied
    form = DokumentUploadForm(request.POST, request.FILES, default_tip=kind.scan_tip)
    handle_upload(request, form, sheet, kind.sheet_field, kind.folder)
    return redirect(f"{reverse(kind.app + ':uredi', args=[sheet.pk])}#{kind.docs_tab}")


def documents_tab(kind, ids, key):
    """The "Документи" tab of the Excel export."""
    from dokumenti.models import Dokument

    f = kind.sheet_field
    rows = [[*key[getattr(d, f + "_id")], d.ime_datoteka, d.tip.naziv if d.tip else "", d.opis, d.created_at]
            for d in Dokument.objects.filter(**{f + "_id__in": ids}).select_related("tip")
            .order_by(f + "__godina", f + "__reden_broj")]
    return ("Документи", ["Година", "Реден број", "Датотека", "Вид", "Опис", "Внесено на"], rows)
