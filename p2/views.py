from datetime import datetime, time

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, DecimalField, OuterRef, Q, Subquery, Sum
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from audit.log import log
from audit.models import AuditEntry
from codebooks.models import Opstina
from core.pdf import render_pdf
from dokumenti import storage
from dokumenti.forms import DokumentUploadForm
from dokumenti.models import SCAN_P2

from .completeness import check_tables
from dokumenti.upload import handle_upload
from p1.views import PAGE_SIZE, PDF_MAX_SHEETS, _date, _int, _fk_fields, last_signatures

from .forms import Pozar2Form, grid_formsets
from .layout import TABS, tab_of_field, tab_of_grid
from .models import GRID_BY_PREFIX, GRIDS, Pozar2

DOCS_TAB = "t9"


def _steta_totals(qs):
    """Per sheet: documents, burnt area (ha) and losses from 9.3. Subqueries, so the
    two one-to-many joins cannot multiply each other's sums."""
    from dokumenti.models import Dokument

    from .models import Steta

    steta = Steta.objects.filter(pozar2=OuterRef("pk")).values("pozar2")
    ha = steta.annotate(
        t=Coalesce(Sum("drzavni_ha"), 0, output_field=DecimalField())
        + Coalesce(Sum("privatni_ha"), 0, output_field=DecimalField())
        + Coalesce(Sum("drugi_ha"), 0, output_field=DecimalField())
    ).values("t")
    zaguba = steta.annotate(t=Sum("zaguba_000den")).values("t")
    docs = Dokument.objects.filter(pozar2=OuterRef("pk")).values("pozar2").annotate(n=Count("pk")).values("n")
    return qs.annotate(
        n_dok=Coalesce(Subquery(docs), 0), ha=Subquery(ha, output_field=DecimalField()),
        zaguba=Subquery(zaguba, output_field=DecimalField()),
    )


def filtered(request):
    """Sheets matching the list filters (shared by list, Excel and PDF). Returns (queryset, exact pk or None)."""
    g = request.GET
    qs = Pozar2.objects.select_related("opstina", "tip_pozar")
    godina, broj, opstina = _int(g.get("godina")), _int(g.get("broj")), _int(g.get("opstina"))
    od, do = _date(g.get("od")), _date(g.get("do"))
    text = (g.get("q") or "").strip()
    if godina:
        qs = qs.filter(godina=godina)
    exact = None
    if broj:
        qs = qs.filter(reden_broj=broj)
        if godina and qs.count() == 1:
            exact = qs.get().pk
    if opstina:
        qs = qs.filter(opstina_id=opstina)
    tz = timezone.get_current_timezone()
    if od:
        qs = qs.filter(vreme_nastanuvanje__gte=datetime.combine(od, time.min, tz))
    if do:
        qs = qs.filter(vreme_nastanuvanje__lte=datetime.combine(do, time.max, tz))
    if text:
        qs = qs.filter(
            Q(naseleno_mesto_ime__icontains=text) | Q(pobliska_lokacija__icontains=text) | Q(korisnik__icontains=text)
            | Q(sopstvenik__icontains=text) | Q(napomena__icontains=text)
        )
    qs = _steta_totals(qs)
    if g.get("bez_dokument"):
        qs = qs.filter(n_dok=0)
    if g.get("nepotpolni"):
        qs = qs.filter(Pozar2.incomplete_q())
    return qs.order_by("-godina", "-reden_broj"), exact


@login_required
@permission_required("p2.view_pozar2", raise_exception=True)
def lista(request):
    g = request.GET
    qs, exact = filtered(request)
    if exact:
        return redirect("p2:uredi", pk=exact)
    page = Paginator(qs, PAGE_SIZE).get_page(g.get("page"))
    for s in page:
        s.missing = s.missing_for_stats()
    params = g.copy()
    params.pop("page", None)
    return render(request, "p2/lista.html", {
        "export_query": params.urlencode(),
        "pdf_max": PDF_MAX_SHEETS,
        "page": page,
        "total": page.paginator.count,
        "opstini": Opstina.objects.order_by("sifra"),
        "godini": Pozar2.objects.order_by("-godina").values_list("godina", flat=True).distinct(),
        "f": g,
        "query": params.urlencode(),
    })


def _error_tabs(form, formsets):
    where, grid_tab = tab_of_field(), tab_of_grid()
    tabs = {where.get(name, "t1") for name in form.errors if name != "__all__"}
    tabs |= {grid_tab[p] for p, fs in formsets.items() if fs.total_error_count()}
    return tabs


def _render_form(request, form, formsets, sheet, read_only):
    return render(request, "p2/forma.html", {
        "form": form,
        "sheet": sheet,
        "tabs": [
            (key, title, [(heading, [form[f] for f in fields]) for heading, fields in sections],
             [(GRID_BY_PREFIX[p], formsets[p]) for p in grids])
            for key, title, sections, grids in TABS
        ],
        "error_tabs": _error_tabs(form, formsets) if form.is_bound else set(),
        "read_only": read_only,
        "documents": sheet.dokumenti.select_related("tip", "created_by") if sheet.pk else [],
        "upload_form": DokumentUploadForm(default_tip=SCAN_P2),
        "upload_url": reverse("p2:dokumenti", args=[sheet.pk]) if sheet.pk else "",
        "missing": sheet.missing_for_stats() if sheet.pk else [],
        "missing_required": (getattr(form, "missing_required", []) + getattr(form, "missing_tables", []))
        if form.is_bound else [],
        "can_upload": request.user.has_perm("dokumenti.add_dokument"),
        "can_delete_doc": request.user.has_perm("dokumenti.delete_dokument"),
        "docs_tab": DOCS_TAB,
    })


def _valid(form, formsets):
    ok = form.is_valid()
    ok = all([fs.is_valid() for fs in formsets.values()]) and ok
    # Tables that must have a row filled, and section 10 (agricultural or forest).
    form.missing_tables = check_tables(form, formsets) if not formsets["g71"].read_only else []
    return ok and not form.missing_tables


def _save(request, form, formsets, creating):
    sheet = form.save(commit=False)
    if creating:
        sheet.created_by = request.user
    sheet.updated_by = request.user
    sheet.save()
    for fs in formsets.values():
        fs.instance = sheet
        fs.save()
    sheet.create_grid_rows()
    return sheet


@login_required
@permission_required("p2.add_pozar2", raise_exception=True)
def nov(request):
    sheet = Pozar2()
    if request.method == "POST":
        form = Pozar2Form(request.POST, instance=sheet)
        formsets = grid_formsets(sheet, request.POST)
        if _valid(form, formsets):
            try:
                with transaction.atomic():
                    sheet = _save(request, form, formsets, creating=True)
            except IntegrityError:
                form.add_error("reden_broj", "Бројот е зафатен во меѓувреме. Следен слободен: "
                               f"{Pozar2.next_number(form.cleaned_data['godina'])}.")
            else:
                messages.success(request, f"Зачуван е {sheet}.")
                return redirect(f"{reverse('p2:uredi', args=[sheet.pk])}#{request.POST.get('_tab', 't1')}")
    else:
        year = timezone.localdate().year
        form = Pozar2Form(instance=sheet, initial={"godina": year, "reden_broj": Pozar2.next_number(year),
                                                   **last_signatures(Pozar2, request.user)})
        formsets = grid_formsets(sheet)
    return _render_form(request, form, formsets, sheet, read_only=False)


@login_required
@permission_required("p2.view_pozar2", raise_exception=True)
def uredi(request, pk):
    sheet = get_object_or_404(Pozar2, pk=pk)
    read_only = not request.user.has_perm("p2.change_pozar2")
    if request.method == "POST":
        if read_only:
            raise PermissionDenied
        with transaction.atomic():
            sheet = Pozar2.objects.select_for_update().get(pk=pk)
            form = Pozar2Form(request.POST, instance=sheet)
            formsets = grid_formsets(sheet, request.POST)
            if _valid(form, formsets):
                if form.cleaned_data.get("loaded_version") != sheet.updated_at.isoformat():
                    form.add_error(None, "Листот е изменет од друг корисник откако го отворивте. "
                                         "Отворете го повторно и внесете ги промените пак.")
                else:
                    sheet = _save(request, form, formsets, creating=False)
                    messages.success(request, f"Зачуван е {sheet}.")
                    return redirect(f"{reverse('p2:uredi', args=[sheet.pk])}#{request.POST.get('_tab', 't1')}")
    else:
        log(AuditEntry.Action.VIEW, sheet)
        form = Pozar2Form(instance=sheet, read_only=read_only)
        formsets = grid_formsets(sheet, read_only=read_only)
    return _render_form(request, form, formsets, sheet, read_only)


@login_required
@permission_required("p2.delete_pozar2", raise_exception=True)
def izbrisi(request, pk):
    sheet = get_object_or_404(Pozar2, pk=pk)
    if request.method == "POST":
        name = str(sheet)
        paths = [d.pateka for d in sheet.dokumenti.all()]
        with transaction.atomic():
            sheet.delete()
        for p in paths:
            storage.delete(p)
        messages.success(request, f"Избришан е {name}.")
        return redirect("p2:lista")
    return render(request, "p2/izbrisi.html", {"sheet": sheet, "n_dok": sheet.dokumenti.count()})


def _print_context(sheet):
    blocks = {}
    for grid in GRIDS:
        rows = list(grid.rows(sheet))
        totals = {n: sum((getattr(r, n) or 0) for r in rows) for n in grid.totals}
        blocks[grid.prefix] = {"grid": grid, "rows": rows, "totals": totals}
    # 10.2.4: one table per measure (ha / m³), each with its own total.
    suma = {}
    for r in blocks["g1024"]["rows"]:
        suma.setdefault(r.merka, []).append(r)
    suma_tables = [
        (merka, rows, {n: sum((getattr(r, n) or 0) for r in rows) for n in GRID_BY_PREFIX["g1024"].totals})
        for merka, rows in suma.items()
    ]
    return {"s": sheet, "b": blocks, "suma_tables": suma_tables, "steta": sheet.steta_vkupno(),
            "printed_at": timezone.localtime()}


@login_required
@permission_required("p2.print_pozar2", raise_exception=True)
def pecati(request, pk):
    sheet = get_object_or_404(Pozar2.objects.select_related(*_fk_fields(Pozar2)), pk=pk)
    log(AuditEntry.Action.VIEW, sheet, changes={"pecatenje": "html"})
    return render(request, "p2/pecati.html", _print_context(sheet))


@login_required
@permission_required("p2.print_pozar2", raise_exception=True)
def pdf(request, pk):
    sheet = get_object_or_404(Pozar2.objects.select_related(*_fk_fields(Pozar2)), pk=pk)
    log(AuditEntry.Action.EXPORT, sheet, changes={"pecatenje": "pdf"})
    response = HttpResponse(render_pdf("p2/pecati.html", _print_context(sheet), request), content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="P2_{sheet.godina}_{sheet.reden_broj}.pdf"'
    return response


@login_required
@permission_required("dokumenti.add_dokument", raise_exception=True)
@require_POST
def dodadi_dokumenti(request, pk):
    sheet = get_object_or_404(Pozar2, pk=pk)
    if not request.user.has_perm("p2.view_pozar2"):
        raise PermissionDenied
    form = DokumentUploadForm(request.POST, request.FILES, default_tip=SCAN_P2)
    handle_upload(request, form, sheet, "pozar2", "P2")
    return redirect(f"{reverse('p2:uredi', args=[sheet.pk])}#{DOCS_TAB}")


@login_required
@permission_required("p2.print_pozar2", raise_exception=True)
def pdf_lista(request):
    """All sheets of the current list filter in one PDF (at most PDF_MAX_SHEETS)."""
    qs, _ = filtered(request)
    n = qs.count()
    if n == 0 or n > PDF_MAX_SHEETS:
        messages.error(request, "Нема листови за печатење." if n == 0 else
                       f"Избрани се {n} листа. Во еден PDF може најмногу {PDF_MAX_SHEETS}: стеснете го пребарувањето "
                       f"(на пр. по месец).")
        return redirect(f"{reverse('p2:lista')}?{request.GET.urlencode()}")
    sheets = list(qs.order_by("godina", "reden_broj").select_related(*_fk_fields(Pozar2)))
    log(AuditEntry.Action.EXPORT, None, changes={"pecatenje": "pdf", "listovi_p2": [s.broj for s in sheets]})
    context = {"sheets": [_print_context(s) for s in sheets], "printed_at": timezone.localtime()}
    response = HttpResponse(render_pdf("p2/pecati_lista.html", context, request), content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="P2_listovi_{len(sheets)}.pdf"'
    return response


@login_required
@permission_required("p2.view_pozar2", raise_exception=True)
def excel(request):
    """Every field of every sheet in the current list filter; each paper table on its own tab."""
    from core.excel import workbook_response
    from dokumenti.models import Dokument

    from .export import grid_tab, sheet_columns, sheet_row

    qs, _ = filtered(request)
    sheets = list(qs.order_by("godina", "reden_broj").select_related(*_fk_fields(Pozar2)))
    ids = [s.pk for s in sheets]
    key = {s.pk: (s.godina, s.reden_broj) for s in sheets}
    tabs = [("Лист П-2", sheet_columns(), [sheet_row(s) for s in sheets])]
    tabs += [grid_tab(g, ids, key) for g in GRIDS]
    tabs.append(("Документи", ["Година", "Реден број", "Датотека", "Вид", "Опис", "Внесено на"],
                 [[*key[d.pozar2_id], d.ime_datoteka, d.tip.naziv if d.tip else "", d.opis, d.created_at]
                  for d in Dokument.objects.filter(pozar2_id__in=ids).select_related("tip")
                  .order_by("pozar2__godina", "pozar2__reden_broj")]))
    log(AuditEntry.Action.EXPORT, None, changes={"excel": "p2", "listovi": len(sheets)})
    return workbook_response(tabs, f"P2_listovi_{len(sheets)}.xlsx",
                             title=f"Лист П-2 · {len(sheets)} листови · {timezone.localtime():%d.%m.%Y %H:%M}")
