from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.template.loader import render_to_string
from django.utils import timezone
from django.views.decorators.cache import never_cache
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
    """This year's sheets: how many, how many with missing data and how many without a scan."""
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
        "url_incomplete": f"{base}?godina={year}&nepotpolni=1",
        "url_without_doc": f"{base}?godina={year}&bez_dokument=1",
        "can_add": user.has_perm(f"{app}.add_{model._meta.model_name}"),
    }


SHOWN_FIRES = 4  # the home page shows the latest ones; all of them are on the map page
SHOWN_VEHICLES = 5  # up to this many vehicles at the station have a line each, more share one line


def _duty(user):
    """Which shift is on duty now and which one is next. How many people are at work: for those who enter fires."""
    from aktivni.duty import on_duty
    from smeni import raspored
    from smeni.models import Postavki, Smena

    now = timezone.localtime()
    duty = raspored.now_on_duty(now, Postavki.current().anchor)
    shifts = {s.broj: s for s in Smena.objects.all()}
    # A night shift belongs to the day it started: after midnight its people are on yesterday's page.
    started = now.date() - timedelta(days=1) if duty["phase"] == raspored.NIGHT and now.hour < 7 else now.date()
    people = on_duty(now) if user.has_perm("aktivni.add_aktivenpozar") else None
    return {"shift": shifts.get(duty["shift"]), "next": shifts.get(duty["next"]), "until": duty["next_at"].split()[0],
            "tomorrow": "утре" in duty["next_at"], "night": duty["phase"] == raspored.NIGHT, "started": started,
            "people": people if people and people["vo_smena"] else None}


def _board(request):
    """What is happening now, each part only for those who may see it: shift on duty, fires, vehicles, unfinished sheets."""
    from aktivni.models import AktivenPozar
    from aktivni.views import points
    from vozila.models import Izlez, Vozilo

    user, board = request.user, {"now": timezone.localtime()}
    if user.has_perm("smeni.view_raspored"):
        board["duty"] = _duty(user)
    if user.has_perm("aktivni.view_aktivenpozar"):
        fires = list(AktivenPozar.objects.filter(likvidiran__isnull=True).select_related("opstina", "smena"))
        board.update(fires=fires[:SHOWN_FIRES], fires_total=len(fires), points=points(fires))
    if user.has_perm("vozila.view_izlez"):
        out = list(Izlez.objects.filter(vrati__isnull=True).select_related("vozilo", "pozar").order_by("trgna"))
        in_station = list(Vozilo.objects.filter(aktivno=True).exclude(pk__in=[t.vozilo_id for t in out]).order_by("ime"))
        board.update(out=out, in_station=in_station, one_line=len(in_station) > SHOWN_VEHICLES)
    board["summaries"] = _summaries(user)
    if board["summaries"]:
        board["todo"] = [(s[n], s["label"], text, s[url]) for n, text, url in (
            ("incomplete", "со недовршени податоци", "url_incomplete"), ("without_doc", "без прикачен скен", "url_without_doc"),
        ) for s in board["summaries"] if s[n]]
    return board


def _summaries(user):
    from p1.models import Pozar
    from p2.models import Pozar2

    year = timezone.localdate().year
    summaries = []
    if user.has_perm("p1.view_pozar"):
        summaries.append(_summary(Pozar, "p1", year, user))
    if user.has_perm("p2.view_pozar2"):
        summaries.append(_summary(Pozar2, "p2", year, user))
    return summaries


@login_required
def home(request):
    from aktivni.views import SKOPJE

    roles = sorted(request.user.role_names, key=lambda r: ROLE_ORDER.index(r) if r in ROLE_ORDER else 99)
    return render(request, "core/home.html", {"roles": roles, "centre": SKOPJE, **_board(request)})


@login_required
@never_cache
def board(request):
    """The home page asks for this every 30 seconds (static/js/pocetna.js) and shows what has changed. It is not
    activity of the person: the login still runs out after 30 minutes without use (core.middleware)."""
    context = _board(request)
    parts = {"now": "core/_now.html"}
    parts.update({name: f"core/_{name}.html" for name, key in (("duty", "duty"), ("fires", "fires"), ("vehicles", "out"),
                                                               ("todo", "todo")) if key in context})
    response = JsonResponse({"parts": {k: render_to_string(t, context, request=request) for k, t in parts.items()},
                             "points": context.get("points", [])})
    response.not_activity = True
    return response
