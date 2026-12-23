from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import Q
from django.http import Http404, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from audit.log import log
from audit.models import AuditEntry
from core.excel import workbook_response

from . import maska, podatoci, razgovor, usluga
from .models import Prasanje

LOST = "Одговорот не стигна (серверот е рестартиран во меѓувреме). Поставете го прашањето повторно."


def _mine(request):
    """Only the person who asked sees a question and its files."""
    return Prasanje.objects.filter(user=request.user)


def _waiting(q):
    return q.status == Prasanje.Status.CEKA and timezone.now() - q.created_at < razgovor.STALE_AFTER


def _page(request, template, **ctx):
    """The full page, or for the pop-up (static/js/asistent-prozorec.js) only its content."""
    pop = bool(request.headers.get("X-Prozorec"))
    spent, limit = razgovor.spent_this_month(), razgovor.limit()
    response = render(request, "asistent/_prozorec_sodrzina.html" if pop else template, {
        "prozorec": pop,
        "vklucen": razgovor.enabled(), "usluga": usluga.shown_as(), "se_plaka": any(not s.free for s in usluga.services()), "potroseno": spent, "limit": limit, "max_znaci": razgovor.MAX_QUESTION,
        "vidi_cena": request.user.has_perm("audit.view_auditentry"), **ctx})
    if pop:
        response["X-Prozorec"] = "1"
    return response


@login_required
@permission_required("asistent.koristi", raise_exception=True)
def pocetok(request):
    first = _mine(request).filter(prvo__isnull=True).order_by("-pk")[:15]
    return _page(request, "asistent/pocetok.html", razgovori=first)


@login_required
@permission_required("asistent.koristi", raise_exception=True)
@require_POST
def prasaj(request):
    first = None
    if request.POST.get("prvo"):
        if not request.POST["prvo"].isdecimal():
            raise Http404
        first = get_object_or_404(_mine(request), pk=request.POST["prvo"][:18], prvo__isnull=True)
    if not razgovor.enabled():
        messages.error(request, "Асистентот не е вклучен.")
        return redirect("asistent:pocetok")
    try:
        q = razgovor.ask(request.user, request.POST.get("tekst", ""), first)
    except razgovor.AssistantError as err:
        messages.error(request, str(err))
        return redirect("asistent:razgovor", first.pk) if first else redirect("asistent:pocetok")
    return redirect(reverse("asistent:razgovor", args=[first.pk if first else q.pk]) + f"#p{q.pk}")


@login_required
@permission_required("asistent.koristi", raise_exception=True)
def razgovor_(request, pk):
    first = get_object_or_404(_mine(request), pk=pk, prvo__isnull=True)
    asked = []
    for q in _mine(request).filter(Q(pk=first.pk) | Q(prvo=first)).order_by("pk"):
        waiting = _waiting(q)
        lost = q.status == Prasanje.Status.CEKA and not waiting
        asked.append({"q": q, "ceka": waiting, "greska": lost or q.status == Prasanje.Status.GRESKA,
                      "odgovor": LOST if lost else maska.show(q.odgovor, request.user),
                      "izvori": [maska.show(i, request.user) for i in q.izvori],
                      "excel": [maska.show(e["naslov"], request.user) for e in q.excel]})
    return _page(request, "asistent/razgovor.html", prvo=first, prasanja=asked, ceka=asked[-1]["ceka"], posledno=asked[-1]["q"])


@login_required
@permission_required("asistent.koristi", raise_exception=True)
def sostojba(request, pk):
    return JsonResponse({"ceka": _waiting(get_object_or_404(_mine(request), pk=pk))})


@login_required
@permission_required("asistent.koristi", raise_exception=True)
def excel(request, pk, n):
    """The file is made now, from the records as they are and with what this user may see now."""
    q = get_object_or_404(_mine(request), pk=pk)
    if not n < len(q.excel):
        raise Http404
    spec, user = q.excel[n], request.user
    tabs, formats, bold = [], [], []
    try:
        for i, t in enumerate(spec["tabeli"]):
            table = podatoci.table(user, t["izvor"], t["parametri"])
            rows = [[(f"{v.prezime} {v.ime}" if v else "") if c.access == podatoci.STAFF else v
                     for c, v in zip(table.cols, row)] for row in table.rows]
            if totals := table.totals():
                label = next((k for k, c in enumerate(table.cols) if not c.total), None)
                if label is not None:
                    totals[label] = "Вкупно"
                rows.append(totals)
                bold.append(i)
            tabs.append((maska.show(t["ime"], user)[:28], [c.label for c in table.cols], rows))
            formats.append({k: c.fmt for k, c in enumerate(table.cols) if c.fmt})
    except podatoci.DataError as err:  # e.g. the account lost a permission since
        messages.error(request, f"Датотеката не може да се направи: {err}")
        return redirect("asistent:razgovor", q.prvo_id or q.pk)
    log(AuditEntry.Action.EXPORT, q, changes={"excel": [podatoci.describe(t["izvor"], t["parametri"]) for t in spec["tabeli"]]})
    return workbook_response(tabs, f"bppz_{timezone.localdate():%Y-%m-%d}_{q.pk}-{n + 1}.xlsx",
                             title=maska.show(spec["naslov"], user), number_formats=formats, bold_last_row=bold)
