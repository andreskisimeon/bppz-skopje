from datetime import datetime, time

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from aktivni.sheets import initial_from_fire, link_fire
from audit.log import log
from core import sheetviews
from core.sheetviews import fk_fields
from audit.models import AuditEntry
from codebooks.models import Opstina, Teskotija
from dokumenti.models import SCAN_P1

from dokumenti.forms import DokumentUploadForm

from .forms import PozarForm, ucesnik_formset
from .layout import TABS, tab_of_field
from .models import Pozar

PAGE_SIZE = 50


def _int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _date(value):
    """A date typed as 14.01.2026 (as shown everywhere on the site); 2026-01-14 is accepted too."""
    for fmt in ("%d.%m.%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime((value or "").strip(), fmt).date()
        except ValueError:
            continue
    return None




def filtered(request):
    """The sheets matching the list filters in the query string (shared by list, Excel and PDF).
    Returns (queryset, pk) where pk is set when year + number name exactly one sheet."""
    g = request.GET
    qs = Pozar.objects.select_related("opstina", "gradezen_objekt", "soobrakjajno_sredstvo", "ostanato", "pricina").annotate(n_dok=Count("dokumenti")).order_by(
        "-godina", "-reden_broj"
    )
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
        qs = qs.filter(pozar_nastanal__gte=datetime.combine(od, time.min, tz))
    if do:
        qs = qs.filter(pozar_nastanal__lte=datetime.combine(do, time.max, tz))
    if text:
        qs = qs.filter(
            Q(ulica_broj__icontains=text) | Q(osteten_ime__icontains=text) | Q(napomena__icontains=text)
            | Q(komandir_na_ceta__icontains=text)
        )
    if g.get("bez_dokument"):
        qs = qs.filter(n_dok=0)
    if g.get("nepotpolni"):
        qs = qs.filter(Pozar.incomplete_q())
    return qs, exact


@login_required
@permission_required("p1.view_pozar", raise_exception=True)
def lista(request):
    g = request.GET
    qs, exact = filtered(request)
    if exact:
        # "Најди лист": an exact year + number opens the sheet directly.
        return redirect("p1:uredi", pk=exact)
    page = Paginator(qs, PAGE_SIZE).get_page(g.get("page"))
    for s in page:
        s.missing = s.missing_for_stats()
    params = g.copy()
    params.pop("page", None)
    export_params = params.copy()
    return render(request, "p1/lista.html", {
        "export_query": export_params.urlencode(),
        "pdf_max": KIND.pdf_max,
        "page": page,
        "total": page.paginator.count,
        "opstini": Opstina.objects.order_by("sifra"),
        "godini": Pozar.objects.order_by("-godina").values_list("godina", flat=True).distinct(),
        "f": g,
        "query": params.urlencode(),
    })


def _error_tabs(form, formset):
    where = tab_of_field()
    tabs = {where.get(name, "t1") for name in form.errors if name != "__all__"}
    if formset.total_error_count():
        tabs.add("t5")
    return tabs


def _done_tabs(form, sheet, error_tabs, missing_required):
    """Tabs with everything required filled: a ✓ in the tab list. Nothing for a new, empty sheet."""
    from .completeness import incomplete_tabs

    if form.is_bound:
        bad = set(error_tabs) | {tab for _, tab in missing_required}
    elif sheet.pk:
        bad = incomplete_tabs(sheet)
    else:
        return set()
    return {t[0] for t in TABS} - bad


def _render_form(request, form, formset, sheet, read_only):
    error_tabs = _error_tabs(form, formset) if form.is_bound else set()
    missing_required = (getattr(form, "missing_required", []) + getattr(formset, "missing_required", [])) if form.is_bound else []
    documents = sheet.dokumenti.select_related("tip", "created_by") if sheet.pk else []
    return render(request, "p1/forma.html", {
        "form": form,
        "formset": formset,
        "sheet": sheet,
        "tabs": [
            (key, title, [(heading, [form[f] for f in fields]) for heading, fields in sections])
            for key, title, sections in TABS
        ],
        "error_tabs": error_tabs,
        "done_tabs": _done_tabs(form, sheet, error_tabs, missing_required),
        "missing_required": missing_required,
        "read_only": read_only,
        "documents": documents,
        "upload_form": DokumentUploadForm(default_tip=SCAN_P1),
        "upload_url": reverse("p1:dokumenti", args=[sheet.pk]) if sheet.pk else "",
        "missing": sheet.missing_for_stats() if sheet.pk else [],
        "can_upload": request.user.has_perm("dokumenti.add_dokument"),
        "can_delete_doc": request.user.has_perm("dokumenti.delete_dokument"),
    })


def _save(request, form, formset, creating):
    sheet = form.save(commit=False)
    if creating:
        sheet.created_by = request.user
    sheet.updated_by = request.user
    sheet.save()
    form.save_m2m()
    formset.instance = sheet
    formset.save()
    sheet.create_participant_rows()
    return sheet


@login_required
@permission_required("p1.add_pozar", raise_exception=True)
def nov(request):
    sheet = Pozar()
    if request.method == "POST":
        form = PozarForm(request.POST, instance=sheet)
        formset = ucesnik_formset(sheet, request.POST)
        if all([form.is_valid(), formset.is_valid()]):  # both checked: every empty field is shown at once
            try:
                with transaction.atomic():
                    sheet = _save(request, form, formset, creating=True)
            except IntegrityError:
                # Someone else took the number between the check and the save.
                form.add_error("reden_broj", "Бројот е зафатен во меѓувреме. Следен слободен: "
                               f"{Pozar.next_number(form.cleaned_data['godina'])}.")
            else:
                link_fire(request, "p1", sheet)
                messages.success(request, f"Зачуван е {sheet}.")
                return redirect(f"{reverse('p1:uredi', args=[sheet.pk])}#{request.POST.get('_tab', 't1')}")
    else:
        year = timezone.localdate().year
        from_fire, fire = initial_from_fire(request, "p1")
        if fire:
            messages.info(request, f"Адресата, општината и времињата се преземени од „{fire}“. Проверете ги.")
        form = PozarForm(instance=sheet, initial={**from_fire, "godina": year, "reden_broj": Pozar.next_number(year),
                                                  **last_signatures(Pozar, request.user)})
        formset = ucesnik_formset(sheet)
    return _render_form(request, form, formset, sheet, read_only=False)


@login_required
@permission_required("p1.view_pozar", raise_exception=True)
def uredi(request, pk):
    sheet = get_object_or_404(Pozar, pk=pk)
    read_only = not request.user.has_perm("p1.change_pozar")
    if request.method == "POST":
        if read_only:
            raise PermissionDenied
        with transaction.atomic():
            sheet = Pozar.objects.select_for_update().get(pk=pk)
            form = PozarForm(request.POST, instance=sheet)
            formset = ucesnik_formset(sheet, request.POST)
            if all([form.is_valid(), formset.is_valid()]):  # both checked: every empty field is shown at once
                if form.cleaned_data.get("loaded_version") != sheet.updated_at.isoformat():
                    form.add_error(None, "Листот е изменет од друг корисник откако го отворивте. "
                                         "Отворете го повторно и внесете ги промените пак.")
                else:
                    try:
                        with transaction.atomic():  # savepoint: a number clash keeps the form and the typed changes
                            sheet = _save(request, form, formset, creating=False)
                    except IntegrityError:
                        form.add_error("reden_broj", "Бројот е зафатен во меѓувреме. Следен слободен: "
                                       f"{Pozar.next_number(form.cleaned_data['godina'])}.")
                    else:
                        messages.success(request, f"Зачуван е {sheet}.")
                        return redirect(f"{reverse('p1:uredi', args=[sheet.pk])}#{request.POST.get('_tab', 't1')}")
    else:
        log(AuditEntry.Action.VIEW, sheet)
        form = PozarForm(instance=sheet, read_only=read_only)
        formset = ucesnik_formset(sheet, read_only=read_only)
    return _render_form(request, form, formset, sheet, read_only)


@login_required
@permission_required("p1.delete_pozar", raise_exception=True)
def izbrisi(request, pk):
    return sheetviews.delete(request, pk, KIND)


def last_signatures(model, user):
    """Командир на чета / Командант from this user's last sheet (else anyone's), so they need not be retyped."""
    last = (model.objects.filter(created_by=user).order_by("-created_at").first()
            or model.objects.exclude(komandir_na_ceta="", komandant="").order_by("-created_at").first())
    if last is None:
        return {}
    return {"komandir_na_ceta": last.komandir_na_ceta, "komandant": last.komandant}


def _print_context(sheet):
    ucesnici = list(sheet.ucesnici.select_related("tip_ucesnik"))
    return {
        "s": sheet,
        "ucesnici": ucesnici,
        "teskotii": list(sheet.teskotii.order_by("sifra")),
        # Paper form, section 7 and 10.VII: the time rows and every printed difficulty.
        "times": [("Пријавата е примена:", sheet.prijava_primena), ("Дојдено е на местото:", sheet.dojdeno_na_mesto),
                  ("Пожарот е локализиран:", sheet.pozar_lokaliziran), ("Пожарот е ликвидиран:", sheet.pozar_likvidiran),
                  ("Интервенцијата е завршена:", sheet.intervencija_zavrsena)],
        "teskotii_opcii": [(t.sifra, t.naziv, False) for t in Teskotija.objects.filter(aktiven=True).order_by("sifra")],
        "ucesnici_vkupno": {
            "vozila": sum(u.broj_pp_vozila or 0 for u in ucesnici),
            "ucesnici": sum(u.broj_ucesnici or 0 for u in ucesnici),
            "casovi": sum(u.broj_rabotni_casovi or 0 for u in ucesnici),
        },
        "printed_at": timezone.localtime(),
    }


@login_required
@permission_required("p1.print_pozar", raise_exception=True)
def pecati(request, pk):
    return sheetviews.print_page(request, pk, KIND)


@login_required
@permission_required("p1.print_pozar", raise_exception=True)
def pdf(request, pk):
    return sheetviews.pdf(request, pk, KIND)


@login_required
@permission_required("dokumenti.add_dokument", raise_exception=True)
@require_POST
def dodadi_dokumenti(request, pk):
    return sheetviews.upload(request, pk, KIND)


@login_required
@permission_required("p1.print_pozar", raise_exception=True)
def pdf_lista(request):
    return sheetviews.pdf_list(request, KIND)


@login_required
@permission_required("p1.view_pozar", raise_exception=True)
def excel(request):
    """Every field of every sheet in the current list filter, plus participants, difficulties and documents."""
    from core.excel import workbook_response
    from .export import sheet_columns, sheet_row
    from .models import PozarTeskotija, PozarUcesnik

    qs, _ = filtered(request)
    sheets = list(qs.order_by("godina", "reden_broj").select_related(*fk_fields(Pozar)))
    ids = [s.pk for s in sheets]
    key = {s.pk: (s.godina, s.reden_broj) for s in sheets}
    tabs = [
        ("Лист П-1", sheet_columns(), [sheet_row(s) for s in sheets]),
        ("11 Учесници", ["Година", "Реден број", "Учесници", "ПП возила", "Учесници (број)", "Работни часови"],
         [[*key[u.pozar_id], u.tip_ucesnik.naziv, u.broj_pp_vozila, u.broj_ucesnici, u.broj_rabotni_casovi]
          for u in PozarUcesnik.objects.filter(pozar_id__in=ids).select_related("tip_ucesnik")
          .order_by("pozar__godina", "pozar__reden_broj", "tip_ucesnik")]),
        ("10.VII Тешкотии", ["Година", "Реден број", "Шифра", "Тешкотија"],
         [[*key[t.pozar_id], t.teskotija.sifra, t.teskotija.naziv]
          for t in PozarTeskotija.objects.filter(pozar_id__in=ids).select_related("teskotija")
          .order_by("pozar__godina", "pozar__reden_broj", "teskotija")]),
        sheetviews.documents_tab(KIND, ids, key),
    ]
    log(AuditEntry.Action.EXPORT, None, changes={"excel": "p1", "listovi": len(sheets)})
    return workbook_response(tabs, f"P1_listovi_{len(sheets)}.xlsx",
                             title=f"Лист П-1 · {len(sheets)} листови · {timezone.localtime():%d.%m.%Y %H:%M}")




KIND = sheetviews.Kind(
    app="p1", model=Pozar, label="П-1", sheet_field="pozar", folder="", scan_tip=SCAN_P1,
    docs_tab="t7", print_context=_print_context, filtered=filtered, pdf_max=25,
)
