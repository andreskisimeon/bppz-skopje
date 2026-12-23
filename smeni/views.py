from datetime import date
from io import BytesIO

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from audit.log import log
from audit.models import AuditEntry
from core.excel import as_text
from core.pdf import render_pdf

from . import days, raspored
from .forms import OtsustvoForm, VrabotenForm, ZamenaForm
from .models import Otsustvo, Postavki, Smena, Vraboten, Zamena, can_see_sick_note, visible_shifts


def _month(request):
    today = timezone.localdate()
    try:
        y, m = int(request.GET.get("godina", today.year)), int(request.GET.get("mesec", today.month))
        if not (1990 <= y <= 2100 and 1 <= m <= 12):
            raise ValueError
    except ValueError:
        y, m = today.year, today.month
    prev = (y - 1, 12) if m == 1 else (y, m - 1)
    nxt = (y + 1, 1) if m == 12 else (y, m + 1)
    return y, m, prev, nxt


def _smena(request):
    try:
        s = int(request.GET.get("smena", 0))
    except ValueError:
        s = 0
    return s if 1 <= s <= 4 else None


@login_required
@permission_required("smeni.view_raspored", raise_exception=True)
def pregled(request):
    y, m, prev, nxt = _month(request)
    anchor = Postavki.current().anchor
    plan = raspored.month_plan(y, m, anchor)
    holidays = raspored.holidays_in(plan[0].date, plan[-1].date)
    now = timezone.localtime()
    duty = raspored.now_on_duty(now, anchor)
    shifts = {s.broj: s for s in Smena.objects.select_related("komandir")}
    days = [{"p": p, "wd": raspored.WEEKDAYS[p.date.weekday()], "hol": holidays.get(p.date, []),
             "today": p.date == now.date()} for p in plan]
    return render(request, "smeni/pregled.html", {
        "y": y, "m": m, "prev": prev, "nxt": nxt, "month_name": raspored.MONTHS[m], "days": days, "duty": duty,
        "blank": range(plan[0].date.weekday()), "weekdays": [d[:3] for d in raspored.WEEKDAYS],
        "shifts": shifts, "duty_shift": shifts.get(duty["shift"]), "next_shift": shifts.get(duty["next"]),
        "stats": raspored.shift_stats(plan, anchor), "anchor": anchor,
    })


def _staff_q(request, prefix=""):
    """Staff this user may see: their shifts, plus people without a shift for those who see all shifts."""
    q = Q(**{f"{prefix}smena_id__in": _allowed(request)})
    if request.user.has_perm("smeni.view_site_smeni"):
        q |= Q(**{f"{prefix}smena__isnull": True})
    return q


def _allowed(request):
    allowed = visible_shifts(request.user)
    if not allowed:
        raise PermissionDenied("Корисникот нема доделена смена.")
    return allowed


def _matrix_days(rep):
    """Column heads of the hours matrix, with how many of the shift work / are absent that day."""
    today = timezone.localdate()
    days = []
    for i, p in enumerate(rep["plan"]):
        codes = [r.cells[i][0] for r in rep["rows"] if i < len(r.cells)]
        hols = rep["holidays"].get(p.date, [])
        days.append({"p": p, "wd": raspored.WEEKDAYS[p.date.weekday()], "hol": any(h.vid == "state" for h in hols),
                     "hol_some": bool(hols), "hol_names": "; ".join(
                         h.naziv + ("" if h.vid == "state" else f" ({h.veroispoved or h.nacionalnost})") for h in hols),
                     "today": p.date == today, "working": sum(c in ("Д", "Н") for c in codes),
                     "absent": sum(c in ("ГО", "Б", "ПО") for c in codes)})
    return days


def _report_context(request):
    y, m, prev, nxt = _month(request)
    allowed = _allowed(request)
    smena = _smena(request)
    if smena not in allowed:
        smena = allowed[0]
    rep = raspored.month_report(y, m, smena)
    return {
        "y": y, "m": m, "prev": prev, "nxt": nxt, "month_name": raspored.MONTHS[m], "smena": Smena.objects.get(pk=smena),
        "smeni": Smena.objects.filter(pk__in=allowed), "rep": rep,
        "days": _matrix_days(rep),
        "printed_at": timezone.localtime(),
    }


def can_edit_days(user):
    """Changing days in the hours table: the people who manage absences (Командант, administrators)."""
    return all(user.has_perm(f"smeni.{p}_otsustvo") for p in ("add", "change", "delete"))


@login_required
@permission_required("smeni.view_casovi", raise_exception=True)
def casovi(request):
    ctx = _report_context(request)
    ctx["can_edit"] = can_edit_days(request.user)
    ctx["day_choices"] = days.CHOICES
    return render(request, "smeni/casovi.html", ctx)


@login_required
@permission_required("smeni.view_casovi", raise_exception=True)
@require_POST
def casovi_den(request):
    """One day of one employee set from the hours table; back to the same month and shift."""
    if not can_edit_days(request.user):
        raise PermissionDenied
    try:
        pk = int(request.POST.get("vraboten", ""))
    except ValueError:
        raise PermissionDenied
    v = get_object_or_404(Vraboten.objects.filter(_staff_q(request)), pk=pk)
    try:
        d = date.fromisoformat(request.POST.get("datum", ""))
        days.set_day(v, d, request.POST.get("vrednost", ""), request.user)
    except ValueError:
        messages.error(request, "Денот не е променет: непознат датум или вредност.")
    else:
        label = next(t for k, _, t in days.CHOICES if k == request.POST["vrednost"])
        messages.success(request, f"{v.polno_ime}, {d:%d.%m.%Y}: {label}.")
    back = request.POST.get("next", "")
    if not (back.startswith(reverse("smeni:casovi")) or back.startswith(reverse("smeni:den"))):
        back = reverse("smeni:casovi")
    return redirect(f"{back}#v{v.pk}")


@login_required
@permission_required("smeni.view_casovi", raise_exception=True)
def casovi_pecati(request):
    ctx = _report_context(request)
    log(AuditEntry.Action.VIEW, ctx["smena"], changes={"casovi": f"{ctx['m']}/{ctx['y']}", "pecatenje": "html"})
    return render(request, "smeni/casovi_pecati.html", ctx)


@login_required
@permission_required("smeni.view_casovi", raise_exception=True)
def casovi_pdf(request):
    ctx = _report_context(request)
    log(AuditEntry.Action.EXPORT, ctx["smena"], changes={"casovi": f"{ctx['m']}/{ctx['y']}", "pecatenje": "pdf"})
    response = HttpResponse(render_pdf("smeni/casovi_pecati.html", ctx, request), content_type="application/pdf")
    response["Content-Disposition"] = f'inline; filename="casovi_smena{ctx["smena"].broj}_{ctx["y"]}_{ctx["m"]:02d}.pdf"'
    return response


@login_required
@permission_required("smeni.view_casovi", raise_exception=True)
def casovi_excel(request):
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    ctx = _report_context(request)
    rep = ctx["rep"]
    log(AuditEntry.Action.EXPORT, ctx["smena"], changes={"casovi": f"{ctx['m']}/{ctx['y']}", "format": "xlsx"})
    wb = Workbook()
    ws = wb.active
    ws.title = f"Смена {ctx['smena'].broj} {ctx['m']:02d}-{ctx['y']}"
    ws.append([f"Евиденција на работни часови · {ctx['smena']} · {ctx['month_name']} {ctx['y']}"])
    ws["A1"].font = Font(bold=True, size=12)
    ws.append(["Д = денска 07–19, Н = ноќна 19–07 (сите 12 ч на денот кога почнува, 8 ноќни), "
               "ГО / Б / ПО = 8ч во работен ден. Норма = работни денови (пон–пет) без државните празници × 8 ч; "
               "разлика = вкупно − норма (+ прекувремени, − недостасуваат)."])
    ws.append([])
    head = ["Бр.", "Службен број", "Презиме и име", "Работно место"] + [f"{d['p'].date.day}" for d in ctx["days"]] + [
        "Одработени", "Дневни (06–22)", "Ноќни (22–06)", "Недела", "Празник", "ГО", "Б", "ПО", "Вкупно", "Норма",
        "Разлика"]
    ws.append(head)
    hr = ws.max_row
    for cell in ws[hr]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="E2E8F0")
        cell.alignment = Alignment(horizontal="center", wrap_text=True)
    fills = {"c-day": "FDE68A", "c-night": "C7D2FE", "c-go": "FCD34D", "c-b": "FECDD3", "c-po": "BAE6FD"}
    for i, r in enumerate(rep["rows"], start=1):
        e = r.employee
        ws.append([i, e.sluzben_broj or "", f"{e.prezime} {e.ime}", e.rabotno_mesto] + [c[0] for c in r.cells] + [
            r.worked, r.day, r.night, r.sunday, r.holiday, r.vacation, r.sick, r.paid, r.total, r.norm, r.difference])
        for j, c in enumerate(r.cells):
            cell = ws.cell(row=ws.max_row, column=5 + j)
            cell.alignment = Alignment(horizontal="center")
            if c[1] in fills:
                cell.fill = PatternFill("solid", fgColor=fills[c[1]])
    t = rep["totals"]
    ws.append(["", "", "Вкупно смена", ""] + [""] * len(ctx["days"]) + [
        t["worked"], t["day"], t["night"], t["sunday"], t["holiday"], t["vacation"], t["sick"], t["paid"], t["total"],
        t["norm"], t["difference"]])
    for cell in ws[ws.max_row]:
        cell.font = Font(bold=True)
    ws.column_dimensions["C"].width = 28
    ws.column_dimensions["D"].width = 30
    for j in range(len(ctx["days"])):
        ws.column_dimensions[get_column_letter(5 + j)].width = 4
    ws.freeze_panes = ws.cell(row=hr + 1, column=5)
    buf = BytesIO()
    as_text(wb).save(buf)
    response = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    response["Content-Disposition"] = f'attachment; filename="casovi_smena{ctx["smena"].broj}_{ctx["y"]}_{ctx["m"]:02d}.xlsx"'
    return response


# ------------------------------------------------------------------ employees

@login_required
@permission_required("smeni.view_vraboten", raise_exception=True)
def vraboteni(request):
    allowed = _allowed(request)
    qs = Vraboten.objects.select_related("smena").filter(_staff_q(request))
    smena = _smena(request)
    q = (request.GET.get("q") or "").strip()
    if smena:
        qs = qs.filter(smena_id=smena)
    if q:
        qs = qs.filter(Q(ime__icontains=q) | Q(prezime__icontains=q) | Q(sluzben_broj__icontains=q) | Q(rabotno_mesto__icontains=q))
    if not request.GET.get("site"):
        qs = qs.filter(aktiven=True)
    page = Paginator(qs, 60).get_page(request.GET.get("page"))
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "smeni/vraboteni.html", {"page": page, "smena": smena, "q": q,
                                                    "smeni": Smena.objects.filter(pk__in=allowed),
                                                    "query": params.urlencode(), "site": request.GET.get("site")})


def _vraboten_form(request, obj):
    existed, old_smena = bool(obj.pk), obj.smena_id  # read before the form changes obj
    form = VrabotenForm(request.POST or None, instance=obj)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():  # the new shift is never saved without its date
            v = form.save()
            if existed and (v.smena_id != old_smena or form.cleaned_data.get("smena_od")):
                new, v.smena_id = v.smena_id, old_smena
                days.set_shift(v, new, form.cleaned_data["smena_od"] or timezone.localdate())
        messages.success(request, f"Зачуван е {v}.")
        return redirect("smeni:vraboteni")
    return render(request, "smeni/vraboten_forma.html", {"form": form, "obj": obj})


@login_required
@permission_required("smeni.add_vraboten", raise_exception=True)
def vraboten_nov(request):
    return _vraboten_form(request, Vraboten())


@login_required
@permission_required("smeni.change_vraboten", raise_exception=True)
def vraboten_uredi(request, pk):
    return _vraboten_form(request, get_object_or_404(Vraboten, pk=pk))


# ------------------------------------------------------------------ absences

@login_required
@permission_required("smeni.view_otsustvo", raise_exception=True)
def otsustva(request):
    allowed = _allowed(request)
    qs = Otsustvo.objects.select_related("vraboten", "vraboten__smena", "created_by").filter(_staff_q(request, "vraboten__"))
    smena, vid = _smena(request), request.GET.get("vid")
    q = (request.GET.get("q") or "").strip()
    if smena:
        qs = qs.filter(vraboten__smena_id=smena)
    if vid in ("GO", "B", "PO"):
        qs = qs.filter(vid=vid)
    if q:
        qs = qs.filter(Q(vraboten__ime__icontains=q) | Q(vraboten__prezime__icontains=q) | Q(vraboten__sluzben_broj__icontains=q))
    if request.GET.get("godina") and request.GET.get("mesec"):
        month = raspored.month_days(*_month(request)[:2])
        qs = qs.filter(od__lte=month[-1], do__gte=month[0])
    page = Paginator(qs, 50).get_page(request.GET.get("page"))
    rows = [{"o": o, "denovi": raspored.leave_days(o.od, o.do), "note": o.zabeleska if (o.vid != "B" or can_see_sick_note(request.user, o)) else "•••"}
            for o in page]
    params = request.GET.copy()
    params.pop("page", None)
    return render(request, "smeni/otsustva.html", {"page": page, "rows": rows, "smena": smena, "vid": vid, "q": q,
                                                   "smeni": Smena.objects.filter(pk__in=allowed), "query": params.urlencode()})


def _otsustvo_form(request, obj):
    initial = {}
    if not obj.pk and request.GET.get("vraboten"):
        initial = {"vraboten": request.GET.get("vraboten"), "od": request.GET.get("od"), "do": request.GET.get("od")}
    show = request.user.has_perm("smeni.view_bolovanje_detali") and (not obj.pk or can_see_sick_note(request.user, obj))
    form = OtsustvoForm(request.POST or None, instance=obj, initial=initial, show_sick_note=show)
    if request.method == "POST" and form.is_valid():
        o = form.save(commit=False)
        if not o.pk:
            o.created_by = request.user
        o.save()
        n = raspored.leave_days(o.od, o.do)
        messages.success(request, f"Зачувано: {o.kratko} {o.vraboten.polno_ime}, {n} работни дена ({n * raspored.LEAVE_HOURS} ч).")
        return redirect("smeni:otsustva")
    return render(request, "smeni/otsustvo_forma.html", {"form": form, "obj": obj})


@login_required
@permission_required("smeni.add_otsustvo", raise_exception=True)
def otsustvo_novo(request):
    return _otsustvo_form(request, Otsustvo())


@login_required
@permission_required("smeni.change_otsustvo", raise_exception=True)
def otsustvo_uredi(request, pk):
    return _otsustvo_form(request, get_object_or_404(Otsustvo, pk=pk))


@login_required
@permission_required("smeni.delete_otsustvo", raise_exception=True)
@require_POST
def otsustvo_izbrisi(request, pk):
    o = get_object_or_404(Otsustvo, pk=pk)
    text = str(o)
    o.delete()
    messages.success(request, f"Избришано: {text}")
    return redirect("smeni:otsustva")


# ------------------------------------------------------------------ holidays

@login_required
@permission_required("smeni.view_raspored", raise_exception=True)
def praznici(request):
    try:
        y = int(request.GET.get("godina", timezone.localdate().year))
        if not 1990 <= y <= 2100:
            raise ValueError
    except ValueError:
        y = timezone.localdate().year
    found = raspored.holidays_in(date(y, 1, 1), date(y, 12, 31))
    rows = sorted(((d, p) for d, ps in found.items() for p in ps), key=lambda x: (x[0], x[1].vid))
    return render(request, "smeni/praznici.html", {"rows": rows, "y": y, "can_edit": request.user.has_perm("smeni.change_praznik")})


# ------------------------------------------------------------------ swaps, employee card, day view (as in the commander's app)

def can_swap(user):
    return user.has_perm("smeni.change_vraboten") and can_edit_days(user)


@login_required
@permission_required("smeni.view_vraboten", raise_exception=True)
def zameni(request):
    allowed = _allowed(request)
    form = None
    if can_swap(request.user):
        form = ZamenaForm(request.POST or None, shifts=allowed,
                          initial={"datum": timezone.localdate()} if request.method != "POST" else None)
        if request.method == "POST" and form.is_valid():
            c = form.cleaned_data
            try:
                z = days.swap(c["prv"], c["vtor"], c["vid"], c["datum"], c["pricina"], request.user)
            except days.SwapError as e:
                form.add_error(None, str(e))
            else:
                messages.success(request, f"Зачувано: {z}.")
                return redirect("smeni:zameni")
    elif request.method == "POST":
        raise PermissionDenied
    rows = Zamena.objects.select_related("prv", "vtor", "created_by").filter(
        Q(prv__smena_id__in=allowed) | Q(vtor__smena_id__in=allowed))[:100]
    return render(request, "smeni/zameni.html", {"form": form, "rows": rows})


@login_required
@permission_required("smeni.view_casovi", raise_exception=True)
def karton(request, pk):
    """Работнички картон: one person's month, day by day, with the hours by type (printable)."""
    v = get_object_or_404(Vraboten.objects.select_related("smena").filter(_staff_q(request)), pk=pk)
    y, m, prev, nxt = _month(request)
    rep = raspored.month_report(y, m, raspored.listed_shift(v, raspored.month_days(y, m), raspored.shift_history([v.pk]).get(v.pk, [])))
    row = next((r for r in rep["rows"] if r.employee.pk == v.pk), None)
    if row is None:  # inactive: compute just this person
        from .models import IzmenaDen

        plan = rep["plan"]
        absences = list(Otsustvo.objects.filter(vraboten=v, od__lte=plan[-1].date, do__gte=plan[0].date))
        changes = {c.datum: c.vid for c in IzmenaDen.objects.filter(vraboten=v, datum__range=(plan[0].date, plan[-1].date))}
        row = raspored.employee_month(v, plan, absences, rep["holidays"], rep["anchor"], changes,
                                      raspored.shift_history([v.pk]).get(v.pk, []))
    lines = []
    for p, (code, css, title) in zip(rep["plan"], row.cells):
        leave = any(k in css for k in ("c-go", "c-b", "c-po"))
        hours = 12 if code in ("Д", "Н") else (8 if leave and "c-free" not in css else 0)
        lines.append({"date": p.date, "wd": raspored.WEEKDAYS[p.date.weekday()], "code": code, "css": css, "title": title,
                      "hours": hours, "night": 8 if code == "Н" else 0, "changed": "c-edit" in css,
                      "hol": rep["holidays"].get(p.date, [])})
    swaps = Zamena.objects.filter(Q(prv=v) | Q(vtor=v), datum__year=y, datum__month=m).select_related("prv", "vtor")
    return render(request, "smeni/karton.html", {"v": v, "row": row, "lines": lines, "y": y, "m": m, "prev": prev,
                                                  "nxt": nxt, "month_name": raspored.MONTHS[m], "swaps": swaps,
                                                  "printed_at": timezone.localtime()})


@login_required
@permission_required("smeni.view_raspored", raise_exception=True)
def den(request):
    """Дневен преглед: who works the day and the night shift of one date, who is absent, and the commander on duty."""
    today = timezone.localdate()
    try:
        d = date.fromisoformat(request.GET.get("datum", ""))
        if not raspored.FIRST_DAY <= d <= raspored.LAST_DAY:
            raise ValueError
    except ValueError:
        d = today
    # Names only for those who may see staff (a data-entry user with a shift set sees the plan, not the people).
    shifts = visible_shifts(request.user) if request.user.has_perm("smeni.view_vraboten") else []
    roster = days.day_roster(d, shifts)
    plan = roster["plan"]
    smeni = {s.broj: s for s in Smena.objects.select_related("komandir")}
    now = timezone.localtime()
    duty = raspored.now_on_duty(now, Postavki.current().anchor) if d == today else None
    end = None
    if duty:
        end = now.replace(hour=19 if duty["phase"] == raspored.DAY else 7, minute=0, second=0, microsecond=0)
        if end <= now:
            end += timezone.timedelta(days=1)
    return render(request, "smeni/den.html", {
        "d": d, "wd": raspored.WEEKDAYS[d.weekday()], "plan": plan, "roster": roster, "names": bool(shifts),
        "day_shift": smeni.get(plan.day), "night_shift": smeni.get(plan.night),
        "off": [smeni.get(s) for s in plan.off], "hol": raspored.holidays_in(d, d).get(d, []),
        "prev": d - timezone.timedelta(days=1), "next": d + timezone.timedelta(days=1), "today": today,
        "now": now, "duty": duty, "duty_shift": smeni.get(duty["shift"]) if duty else None, "end": end,
        # Commandant and administrators set a person's day here too (as in the hours table).
        "can_edit": bool(shifts) and can_edit_days(request.user), "day_choices": days.CHOICES,
    })
