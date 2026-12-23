from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.http import require_GET

from accounts.roles import ROLE_ORDER


@require_GET
def robots_txt(request):
    return HttpResponse("User-agent: *\nDisallow: /\n", content_type="text/plain")


@require_GET
def ping(request):
    """Asked by forms.js while someone is typing: any request keeps the login from running out after 30 minutes."""
    return HttpResponse(status=204)


def _summary(model, app, year, user):
    """This year's sheets, incomplete ones, sheets without a scan, and the latest entries."""
    from django.db.models import Count
    from django.urls import reverse

    qs = model.objects.all()
    if app == "p2":
        from p2.views import _steta_totals

        qs = _steta_totals(qs)
    else:
        qs = qs.annotate(n_dok=Count("dokumenti"))
    this_year = qs.filter(godina=year)
    base = reverse(f"{app}:lista")
    return {
        "app": app,
        "label": "П-1" if app == "p1" else "П-2",
        "year": year,
        "count": this_year.count(),
        "incomplete": this_year.filter(model.incomplete_q()).count(),
        "without_doc": this_year.filter(n_dok=0).count(),
        "latest": list(qs.order_by("-created_at", "-godina", "-reden_broj")[:5]),
        "url_year": f"{base}?godina={year}",
        "url_incomplete": f"{base}?godina={year}&nepotpolni=1",
        "url_without_doc": f"{base}?godina={year}&bez_dokument=1",
        "can_add": user.has_perm(f"{app}.add_{model._meta.model_name}"),
    }


@login_required
def home(request):
    from django.utils import timezone

    from p1.models import Pozar
    from p2.models import Pozar2

    roles = sorted(request.user.role_names, key=lambda r: ROLE_ORDER.index(r) if r in ROLE_ORDER else 99)
    year = timezone.localdate().year
    summaries = []
    if request.user.has_perm("p1.view_pozar"):
        summaries.append(_summary(Pozar, "p1", year, request.user))
    if request.user.has_perm("p2.view_pozar2"):
        summaries.append(_summary(Pozar2, "p2", year, request.user))
    # One small table (a column per sheet type) and one list of the latest sheets of both types.
    rows = [
        ("Внесени листови", "count", "url_year", False),
        ("Недостасуваат податоци за статистиката", "incomplete", "url_incomplete", True),
        ("Без прикачен скен", "without_doc", "url_without_doc", True),
    ]
    table = [(label, [(s[key], s[url], warn and s[key] > 0) for s in summaries]) for label, key, url, warn in rows]
    latest = sorted(((x, s) for s in summaries for x in s["latest"]), key=lambda t: t[0].created_at, reverse=True)[:6]
    return render(request, "core/home.html", {"roles": roles, "summaries": summaries, "table": table, "latest": latest,
                                              "year": year})
