from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from aktivni.duty import on_duty
from aktivni.models import AktivenPozar
from audit.log import log
from audit.models import AuditEntry
from core.excel import workbook_response

from . import izvestaj
from .forms import IzlezForm, PeriodForm, VoziloForm
from .models import Izlez, Vozilo

OVERLAP = next(c for c in Izlez._meta.constraints if c.name == "izlez_bez_preklop").violation_error_message


def _pk(text):
    """A record number from the address, or None (also for text and absurdly long numbers)."""
    return int(text) if text and text.isdecimal() and len(text) < 10 else None


def _period(request):
    """(form, filters, query string). A wrong date shows its error and falls back to the current month."""
    form = PeriodForm(request.GET)
    form.is_valid()
    c = form.cleaned_data
    first, last = izvestaj.this_month()
    od, do = c.get("od"), c.get("do")
    if form.errors or not (od or do):
        od, do = first, last
    else:
        od, do = od or do.replace(day=1), do or max(last, od)
    f = {"od": od, "do": do, "vozilo": c.get("vozilo"), "namena": c.get("namena")}
    shown = PeriodForm(initial=f)
    shown.problems = [e for errors in form.errors.values() for e in errors]
    params = {"od": f"{od:%d.%m.%Y}", "do": f"{do:%d.%m.%Y}"}
    if f["vozilo"]:
        params["vozilo"] = f["vozilo"].pk
    if f["namena"]:
        params["namena"] = f["namena"]
    return shown, f, urlencode(params)


@login_required
@permission_required("vozila.view_izlez", raise_exception=True)
def dnevnik(request):
    form, f, query = _period(request)
    page = Paginator(izvestaj.trips(**f).order_by("-trgna", "-id"), 50).get_page(request.GET.get("page"))
    return render(request, "vozila/dnevnik.html", {
        "form": form, "f": f, "query": query, "page": page, "now": timezone.now(),
        "nadvor": Izlez.objects.filter(vrati__isnull=True).select_related("vozilo", "pozar", "pozar__opstina").order_by("trgna"),
        "ima_vozila": Vozilo.objects.filter(aktivno=True).exists()})


@login_required
@permission_required("vozila.view_izlez", raise_exception=True)
def casovi(request):
    form, f, query = _period(request)
    return render(request, "vozila/casovi.html", {"form": form, "f": f, "query": query, "rep": izvestaj.report(**f)})


@login_required
@permission_required("vozila.view_izlez", raise_exception=True)
def casovi_excel(request):
    _, f, _ = _period(request)
    rep, h = izvestaj.report(**f), izvestaj.hours
    log(AuditEntry.Action.EXPORT, None, changes={"izvestaj": "casovi_vozila", "od": f"{f['od']}", "do": f"{f['do']}",
                                                 "izlezi": len(rep["trips"])})
    rows, total = rep["rows"], rep["total"]
    chosen = "".join(f" · {x}" for x in (f["vozilo"], dict(Izlez.Namena.choices).get(f["namena"])) if x)
    title = (f"Работни часови на возилата · {f['od']:%d.%m.%Y} – {f['do']:%d.%m.%Y}{chosen} · извезено "
             f"{timezone.localtime():%d.%m.%Y %H:%M}, {request.user.get_full_name() or request.user.username}")

    def line(r):
        return [r.vozilo.ime if r.vozilo else "Вкупно", r.vozilo.registracija if r.vozilo else "", r.izlezi, h(r.vreme),
                h(r.pozar), h(r.drugo), r.motocasovi, r.km, r.nadvor, r.proveri]

    months = izvestaj.months(f["od"], f["do"])
    if len(months) > 36:  # a very long period: only the months that have hours
        months = sorted(total.meseci)
    purposes = [p for p in Izlez.Namena.choices if not f["namena"] or p[0] == f["namena"]]
    zero = timezone.timedelta()
    tabs = [
        ("По возило", ["Возило", "Регистрација", "Излези", "Часови вкупно", "Часови на пожари", "Часови друго",
                       "Моточасови (пумпа)", "Километри", "Без внесено враќање", "Подолги од 24 ч (проверете)"],
         [line(r) for r in rows] + [line(total)]),
        ("По месец (часови)", ["Возило"] + [f"{m:%m.%Y}" for m in months] + ["Вкупно"],
         [[r.vozilo.ime if r.vozilo else "Вкупно"] + [h(r.meseci.get(m, zero)) for m in months] + [h(r.vreme)]
          for r in rows + [total]]),
        ("По намена (часови)", ["Возило"] + [label for _, label in purposes] + ["Вкупно"],
         [[r.vozilo.ime if r.vozilo else "Вкупно"] + [h(r.nameni.get(k, zero)) for k, _ in purposes] + [h(r.vreme)]
          for r in rows + [total]]),
        ("Сите излези", ["Возило", "Регистрација", "Тргна", "Се врати", "Часови", "Намена", "Пожар", "Смена", "Возач",
                         "Моточасови (пумпа)", "Км тргнување", "Км враќање", "Километри", "Забелешка"],
         [[t.vozilo.ime, t.vozilo.registracija, t.trgna, t.vrati or "надвор", h(t.traenje) if t.traenje is not None else None,
           t.get_namena_display(), str(t.pozar) if t.pozar else "", str(t.smena) if t.smena else "", t.vozac, t.motocasovi,
           t.km_pocetok, t.km_kraj, t.km, t.zabeleska] for t in rep["trips"]]),
    ]
    return workbook_response(tabs, f"casovi_vozila_{f['od']:%Y-%m-%d}_{f['do']:%Y-%m-%d}.xlsx", title=title,
                             number_formats=[
                                 {**dict.fromkeys(range(3, 7), "#,##0.00"), 7: "#,##0"},
                                 dict.fromkeys(range(1, len(months) + 2), "#,##0.00"),
                                 dict.fromkeys(range(1, len(purposes) + 2), "#,##0.00"),
                                 {4: "#,##0.00", 9: "#,##0.00"}],
                             bold_last_row=[0, 1, 2])


# ------------------------------------------------------------------ trips

def _izlez_form(request, trip, initial=None):
    form = IzlezForm(request.POST or None, instance=trip, initial=initial)
    if request.method == "POST" and form.is_valid():
        t = form.save(commit=False)
        if not t.pk:
            t.created_by = request.user
        if t.smena_id is None:
            t.smena_id = on_duty(t.trgna)["smena"]
        try:
            with transaction.atomic():
                t.save()
        except IntegrityError:  # saved by someone else a moment ago
            form.add_error(None, OVERLAP)
        else:
            messages.success(request, f"Зачувано: {t}.")
            return redirect("aktivni:detali", pk=t.pozar_id) if t.pozar_id and request.GET.get("pozar") else redirect("vozila:dnevnik")
    back = reverse("vozila:dnevnik")
    if fire := _pk(request.GET.get("pozar")):
        back = reverse("aktivni:detali", args=[fire])
    return render(request, "vozila/izlez_forma.html", {"form": form, "obj": trip, "back": back})


@login_required
@permission_required("vozila.add_izlez", raise_exception=True)
def izlez_nov(request):
    initial = {"trgna": timezone.now(), "vozilo": _pk(request.GET.get("vozilo"))}
    if fire := AktivenPozar.objects.filter(pk=_pk(request.GET.get("pozar"))).first():
        initial.update(pozar=fire.pk, trgna=fire.prijaven, smena=fire.smena_id)
    return _izlez_form(request, Izlez(), initial)


@login_required
@permission_required("vozila.change_izlez", raise_exception=True)
def izlez_uredi(request, pk):
    return _izlez_form(request, get_object_or_404(Izlez.objects.select_related("vozilo"), pk=pk))


@login_required
@permission_required("vozila.change_izlez", raise_exception=True)
@require_POST
@transaction.atomic
def izlez_vrati(request, pk):
    """"Се врати сега": the vehicle is back at the station."""
    t = get_object_or_404(Izlez.objects.select_for_update(of=("self",)).select_related("vozilo"), pk=pk)
    if t.vrati is None:
        t.vrati = max(timezone.now().replace(second=0, microsecond=0), t.trgna)
        t.save(update_fields=["vrati", "updated_at"])
        messages.success(request, f"{t.vozilo.ime} се врати во {timezone.localtime(t.vrati):%H:%M}.")
    if request.POST.get("nazad") == "pozar" and t.pozar_id:
        return redirect("aktivni:detali", pk=t.pozar_id)
    return redirect("core:home" if request.POST.get("nazad") == "pocetna" else "vozila:dnevnik")


@login_required
@permission_required("vozila.delete_izlez", raise_exception=True)
@require_POST
def izlez_izbrisi(request, pk):
    t = get_object_or_404(Izlez.objects.select_related("vozilo"), pk=pk)
    text = str(t)
    t.delete()
    messages.success(request, f"Избришано: {text}")
    return redirect("vozila:dnevnik")


# ------------------------------------------------------------------ list of vehicles

@login_required
@permission_required("vozila.view_vozilo", raise_exception=True)
def spisok(request):
    return render(request, "vozila/spisok.html", {"vozila": Vozilo.objects.annotate(
        n=Count("izlezi"), nadvor=Count("izlezi", filter=Q(izlezi__vrati__isnull=True)))})


def _vozilo_form(request, obj, initial=None):
    form = VoziloForm(request.POST or None, instance=obj, initial=initial)
    if request.method == "POST" and form.is_valid():
        v = form.save()
        messages.success(request, f"Зачувано е возилото {v}.")
        return redirect("vozila:spisok")
    return render(request, "vozila/vozilo_forma.html", {"form": form, "obj": obj})


@login_required
@permission_required("vozila.add_vozilo", raise_exception=True)
def vozilo_novo(request):
    return _vozilo_form(request, Vozilo(), {"ime": request.GET.get("ime", "")[:80]})


@login_required
@permission_required("vozila.change_vozilo", raise_exception=True)
def vozilo_uredi(request, pk):
    return _vozilo_form(request, get_object_or_404(Vozilo, pk=pk))
