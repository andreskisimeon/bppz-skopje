from datetime import datetime, time

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from audit.log import log
from core.pdf import render_pdf
from audit.models import AuditEntry
from codebooks.models import Opstina
from dokumenti import storage
from dokumenti.models import SCAN_P1

from dokumenti.forms import DokumentUploadForm
from dokumenti.upload import handle_upload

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
    try:
        return datetime.strptime(value, "%Y-%m-%d").date()
    except (TypeError, ValueError):
        return None


@login_required
@permission_required("p1.view_pozar", raise_exception=True)
def lista(request):
    g = request.GET
    qs = Pozar.objects.select_related("opstina", "gradezen_objekt", "pricina").annotate(n_dok=Count("dokumenti")).order_by(
        "-godina", "-reden_broj"
    )
    godina, broj, opstina = _int(g.get("godina")), _int(g.get("broj")), _int(g.get("opstina"))
    od, do = _date(g.get("od")), _date(g.get("do"))
    text = (g.get("q") or "").strip()
    if godina:
        qs = qs.filter(godina=godina)
    if broj:
        qs = qs.filter(reden_broj=broj)
        # "Најди лист": an exact year + number opens the sheet directly.
        if godina and qs.count() == 1:
            return redirect("p1:uredi", pk=qs.get().pk)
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
    page = Paginator(qs, PAGE_SIZE).get_page(g.get("page"))
    params = g.copy()
    params.pop("page", None)
    return render(request, "p1/lista.html", {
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


def _render_form(request, form, formset, sheet, read_only):
    documents = sheet.dokumenti.select_related("tip", "created_by") if sheet.pk else []
    return render(request, "p1/forma.html", {
        "form": form,
        "formset": formset,
        "sheet": sheet,
        "tabs": [
            (key, title, [(heading, [form[f] for f in fields]) for heading, fields in sections])
            for key, title, sections in TABS
        ],
        "error_tabs": _error_tabs(form, formset) if form.is_bound else set(),
        "read_only": read_only,
        "documents": documents,
        "upload_form": DokumentUploadForm(default_tip=SCAN_P1),
        "upload_url": reverse("p1:dokumenti", args=[sheet.pk]) if sheet.pk else "",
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
        if form.is_valid() and formset.is_valid():
            try:
                with transaction.atomic():
                    sheet = _save(request, form, formset, creating=True)
            except IntegrityError:
                # Someone else took the number between the check and the save.
                form.add_error("reden_broj", "Бројот е зафатен во меѓувреме. Следен слободен: "
                               f"{Pozar.next_number(form.cleaned_data['godina'])}.")
            else:
                messages.success(request, f"Зачуван е {sheet}.")
                return redirect("p1:uredi", pk=sheet.pk)
    else:
        year = timezone.localdate().year
        form = PozarForm(instance=sheet, initial={"godina": year, "reden_broj": Pozar.next_number(year)})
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
            if form.is_valid() and formset.is_valid():
                if form.cleaned_data.get("loaded_version") != sheet.updated_at.isoformat():
                    form.add_error(None, "Листот е изменет од друг корисник откако го отворивте. "
                                         "Отворете го повторно и внесете ги промените пак.")
                else:
                    sheet = _save(request, form, formset, creating=False)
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
    sheet = get_object_or_404(Pozar, pk=pk)
    if request.method == "POST":
        name = str(sheet)
        paths = [d.pateka for d in sheet.dokumenti.all()]
        with transaction.atomic():
            sheet.delete()
        for p in paths:
            storage.absolute(p).unlink(missing_ok=True)
        messages.success(request, f"Избришан е {name}.")
        return redirect("p1:lista")
    return render(request, "p1/izbrisi.html", {"sheet": sheet, "n_dok": sheet.dokumenti.count()})


def _print_context(sheet):
    ucesnici = list(sheet.ucesnici.select_related("tip_ucesnik"))
    return {
        "s": sheet,
        "ucesnici": ucesnici,
        "teskotii": list(sheet.teskotii.order_by("sifra")),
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
    sheet = get_object_or_404(Pozar.objects.select_related(), pk=pk)
    log(AuditEntry.Action.VIEW, sheet, changes={"pecatenje": "html"})
    return render(request, "p1/pecati.html", _print_context(sheet))


@login_required
@permission_required("p1.print_pozar", raise_exception=True)
def pdf(request, pk):
    sheet = get_object_or_404(Pozar, pk=pk)
    log(AuditEntry.Action.EXPORT, sheet, changes={"pecatenje": "pdf"})
    response = HttpResponse(render_pdf("p1/pecati.html", _print_context(sheet), request), content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="P1_{sheet.godina}_{sheet.reden_broj}.pdf"'
    return response


@login_required
@permission_required("dokumenti.add_dokument", raise_exception=True)
@require_POST
def dodadi_dokumenti(request, pk):
    sheet = get_object_or_404(Pozar, pk=pk)
    form = DokumentUploadForm(request.POST, request.FILES, default_tip=SCAN_P1)
    handle_upload(request, form, sheet, "pozar", "")
    return redirect(f"{reverse('p1:uredi', args=[sheet.pk])}#t7")
