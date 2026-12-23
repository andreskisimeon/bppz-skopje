from datetime import datetime
from pathlib import Path

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import F
from django.core.exceptions import PermissionDenied
from django.conf import settings
from django.http import Http404, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import User
from core.sheetforms import DT_INPUT_FORMATS, YEARS

from vozila import pozari as vozila_pozari
from vozila.models import Vozilo

from . import adresi, geocode, telegram
from .duty import on_duty
from .forms import CENTRES, AktivenPozarForm
from .models import LAT_MAX, LAT_MIN, LNG_MAX, LNG_MIN, AktivenPozar

SKOPJE = (41.9965, 21.4314)


def _fires():
    return list(AktivenPozar.on_map().select_related("opstina", "smena").order_by(F("likvidiran").desc(nulls_first=True), "-prijaven"))


def points(fires):
    return [{"id": f.pk, "lat": float(f.lat), "lng": float(f.lng), "status": f.status,
             "label": f.get_status_display(), "title": f.adresa or (f.opstina.naziv if f.opstina_id else ""),
             "time": timezone.localtime(f.prijaven).strftime("%d.%m. %H:%M"), "url": reverse("aktivni:detali", args=[f.pk])}
            for f in fires]


@login_required
@permission_required("aktivni.view_aktivenpozar", raise_exception=True)
def karta(request):
    fires = _fires()
    return render(request, "aktivni/karta.html", {
        "fires": fires, "points": points(fires), "centre": SKOPJE,
        "active": sum(f.status != AktivenPozar.Status.LIKVIDIRAN for f in fires),
    })


@login_required
@permission_required("aktivni.view_aktivenpozar", raise_exception=True)
def podatoci(request):
    """The map page polls this every 30 seconds: the pins and the list next to the map."""
    fires = _fires()
    html = render_to_string("aktivni/_lista.html", {"fires": fires}, request=request)
    return JsonResponse({"points": points(fires), "html": html,
                         "active": sum(f.status != AktivenPozar.Status.LIKVIDIRAN for f in fires)})


@login_required
@permission_required("aktivni.view_aktivenpozar", raise_exception=True)
def istorija(request):
    qs = AktivenPozar.objects.select_related("opstina", "smena", "p1", "p2")
    page = Paginator(qs, 50).get_page(request.GET.get("strana"))
    return render(request, "aktivni/istorija.html", {"page": page})


@login_required
@permission_required("aktivni.view_aktivenpozar", raise_exception=True)
def detali(request, pk):
    fire = get_object_or_404(AktivenPozar.objects.select_related("opstina", "smena", "p1", "p2", "created_by"), pk=pk)
    return render(request, "aktivni/detali.html", {"fire": fire, "points": points([fire]),
                                                   "vozila": vozila_pozari.on_fire(fire),
                                                   "centre": (float(fire.lat), float(fire.lng)),
                                                   "telegram_on": telegram.enabled(),
                                                   "telegram_resend": telegram.can_resend(fire)})


def _same_fire(user, fire):
    """The fire this one repeats: a double click on the button sends the form twice. Requests of one user wait for
    each other here (row lock until the transaction ends), so the second one sees what the first one saved."""
    User.objects.select_for_update(no_key=True).get(pk=user.pk)
    return AktivenPozar.objects.filter(created_by=user, created_at__gt=timezone.now() - timezone.timedelta(minutes=1),
                                       opis=fire.opis, adresa=fire.adresa, lat=fire.lat, lng=fire.lng, vid=fire.vid).first()


def _form(request, fire):
    moment = fire.prijaven if fire.pk else timezone.now()
    if request.method == "POST":
        with transaction.atomic():
            before = None
            if fire.pk:
                fire = AktivenPozar.objects.select_for_update().get(pk=fire.pk)
                before = vozila_pozari.snapshot(fire)
            form = AktivenPozarForm(request.POST, instance=fire)
            if form.is_valid():
                creating = fire.pk is None
                if not creating and form.cleaned_data.get("loaded_version") != fire.updated_at.isoformat():
                    form.add_error(None, "Пожарот е изменет од друг корисник откако го отворивте (на пр. локализиран "
                                         "или ликвидиран). Отворете го повторно и внесете ги промените пак.")
                else:
                    fire = form.save(commit=False)
                    if creating:
                        if same := _same_fire(request.user, fire):
                            return redirect("aktivni:detali", pk=same.pk)
                        fire.created_by = request.user
                    fire.save()
                    for v in vozila_pozari.follow(fire, request.user, before):
                        messages.warning(request, f"{v}: излезот не е запишан, бидејќи се преклопува со друг излез на "
                                                  "возилото. Внесете кога се вратило, па запишете го излезот подолу.")
                    done = "Пожарот е внесен на картата." if creating else "Зачувани се промените."
                    if creating and telegram.enabled():  # only new fires go to the squad's Telegram group
                        telegram.send_after_save(fire, request.build_absolute_uri(reverse("aktivni:detali", args=[fire.pk])))
                        done += " Се испраќа во Telegram групата на смената."
                    messages.success(request, done)
                    return redirect("aktivni:detali", pk=fire.pk)
            moment = form.cleaned_data.get("prijaven") or moment  # the squad shown is of the time typed
    else:
        initial = {}
        if fire.pk is None:
            now = timezone.now()
            duty = on_duty(now)
            initial = {"smena": duty["smena"], "prijaven": now, "rakovodi": duty["rakovodi"]}
        form = AktivenPozarForm(instance=fire, initial=initial)
    centre = (float(fire.lat), float(fire.lng)) if fire.pk else SKOPJE
    return render(request, "aktivni/forma.html", {"form": form, "fire": fire, "centre": centre, "centres": CENTRES,
                                                  "address_lookup": settings.ADDRESS_LOOKUP,
                                                  "vozila": Vozilo.objects.filter(aktivno=True).order_by("ime"),
                                                  "duty": on_duty(moment)})


@login_required
def adresa(request):
    """Address of the point the form's pin is on (the form fills it in)."""
    if not (request.user.has_perm("aktivni.add_aktivenpozar") or request.user.has_perm("aktivni.change_aktivenpozar")):
        raise PermissionDenied
    if not settings.ADDRESS_LOOKUP:
        raise Http404("Address lookup is off.")
    try:
        lat, lng = float(request.GET["lat"]), float(request.GET["lng"])
    except (KeyError, ValueError):
        return JsonResponse({"error": "lat/lng"}, status=400)
    if not (LAT_MIN <= lat <= LAT_MAX and LNG_MIN <= lng <= LNG_MAX):
        return JsonResponse({"error": "outside"}, status=400)
    found = geocode.reverse(lat, lng)
    return JsonResponse(found or {"error": "unavailable"}, status=200 if found else 503)


@login_required
def najdi(request):
    """Places matching the typed address, from the list on this PC (aktivni/adresi.py): the form pins the first."""
    if not (request.user.has_perm("aktivni.add_aktivenpozar") or request.user.has_perm("aktivni.change_aktivenpozar")):
        raise PermissionDenied
    return JsonResponse({"results": adresi.search(request.GET.get("q", "")[:120])})


def _parse_moment(text):
    for fmt in DT_INPUT_FORMATS:
        try:
            moment = datetime.strptime(text.strip(), fmt)
        except ValueError:
            continue
        return timezone.make_aware(moment) if YEARS[0] <= moment.year <= YEARS[1] else None
    return None


@login_required
def dezurna(request):
    """The squad on duty at the time typed in "Пријавен" (the form fills in shift and commander)."""
    if not (request.user.has_perm("aktivni.add_aktivenpozar") or request.user.has_perm("aktivni.change_aktivenpozar")):
        raise PermissionDenied
    moment = _parse_moment(request.GET.get("vreme", ""))
    if moment is None:
        return JsonResponse({"error": "vreme"}, status=400)
    return JsonResponse(on_duty(moment))


@login_required
@permission_required("aktivni.add_aktivenpozar", raise_exception=True)
def nov(request):
    return _form(request, AktivenPozar())


@login_required
@permission_required("aktivni.change_aktivenpozar", raise_exception=True)
def uredi(request, pk):
    return _form(request, get_object_or_404(AktivenPozar, pk=pk))


@login_required
@permission_required("aktivni.change_aktivenpozar", raise_exception=True)
@require_POST
@transaction.atomic
def status(request, pk):
    """One-click buttons: localised now / extinguished now."""
    fire = get_object_or_404(AktivenPozar.objects.select_for_update(), pk=pk)
    # Times typed a few minutes ahead are allowed by the form: the next step is never before them.
    now = max(filter(None, [timezone.now(), fire.prijaven, fire.lokaliziran]))
    step = request.POST.get("status")
    if step == "lokaliziran" and not fire.lokaliziran and not fire.likvidiran:
        fire.lokaliziran = now
        messages.success(request, "Пожарот е означен како локализиран.")
        if request.POST.get("nazad") == "pocetna":  # clicked on the home page: stay there
            fire.save(update_fields=["lokaliziran", "updated_at"])
            return redirect("core:home")
    elif step == "likvidiran" and not fire.likvidiran:
        fire.lokaliziran = fire.lokaliziran or now
        fire.likvidiran = now
        messages.success(request, "Пожарот е означен како ликвидиран. Пополнете го листот за него.")
    else:
        return redirect("aktivni:detali", pk=pk)
    fire.save(update_fields=["lokaliziran", "likvidiran", "updated_at"])  # never what someone else is changing
    return redirect("aktivni:detali", pk=pk)


@login_required
@permission_required("aktivni.change_aktivenpozar", raise_exception=True)
@require_POST
def telegram_povtorno(request, pk):
    """Send the fire to the shift's Telegram group again (when it failed, or the shift was corrected)."""
    fire = get_object_or_404(AktivenPozar.objects.select_related("smena", "opstina"), pk=pk)
    if not telegram.enabled():
        messages.error(request, "Telegram ботот не е поставен (docs/TELEGRAM.md).")
    else:
        if not telegram.claim(fire):
            messages.info(request, "Пожарот штотуку се испраќа: почекајте малку и освежете ја страницата.")
            return redirect("aktivni:detali", pk=pk)
        result = telegram.send_fire(fire, request.build_absolute_uri(reverse("aktivni:detali", args=[fire.pk])))
        (messages.success if result.startswith("Испратено") else messages.error)(request, result)
    return redirect("aktivni:detali", pk=pk)


@login_required
@permission_required("aktivni.delete_aktivenpozar", raise_exception=True)
@require_POST
def izbrisi(request, pk):
    fire = get_object_or_404(AktivenPozar, pk=pk)
    text = str(fire)
    with transaction.atomic():
        vozila_pozari.drop_untouched(fire)
        fire.delete()
    messages.success(request, f"Избришано: {text}")
    return redirect("aktivni:karta")


# ------------------------------------------------------------------ the map of Skopje, served from this PC

MAP_FILE = Path(__file__).resolve().parent / "map" / "skopje.pmtiles"
_map = {}


def _map_reader():
    """The map file (deploy/fetch_map.py), opened once per worker; None when it is not there."""
    if "reader" not in _map:
        from pmtiles.reader import MmapSource, Reader

        try:
            f = open(MAP_FILE, "rb")
        except FileNotFoundError:
            _map["reader"] = None
        else:
            _map["reader"] = Reader(MmapSource(f))  # the file stays open for the life of the worker
    return _map["reader"]


@login_required
@permission_required("aktivni.view_aktivenpozar", raise_exception=True)
def tile(request, z, x, y):
    """One vector tile of the map (gzip, as stored). No tile there (outside Skopje, beyond zoom 15): 204."""
    reader = _map_reader()
    data = reader.get(z, x, y) if reader is not None and z <= 15 and x < 2 ** z and y < 2 ** z else None
    if not data:
        return HttpResponse(status=204)
    response = HttpResponse(data, content_type="application/x-protobuf")
    if data[:2] == b"\x1f\x8b":
        response["Content-Encoding"] = "gzip"
    response["Cache-Control"] = "private, max-age=604800"
    return response
