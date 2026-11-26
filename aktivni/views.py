from datetime import datetime

from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.core.paginator import Paginator
from django.db.models import F
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.sheetforms import DT_INPUT_FORMATS

from . import geocode
from .duty import on_duty
from .forms import CENTRES, AktivenPozarForm
from .models import LAT_MAX, LAT_MIN, LNG_MAX, LNG_MIN, AktivenPozar

SKOPJE = (41.9965, 21.4314)


def _fires():
    return list(AktivenPozar.on_map().select_related("opstina", "smena").order_by(F("likvidiran").desc(nulls_first=True), "-prijaven"))


def _points(fires):
    return [{"id": f.pk, "lat": float(f.lat), "lng": float(f.lng), "status": f.status,
             "label": f.get_status_display(), "title": f.adresa or (f.opstina.naziv if f.opstina_id else ""),
             "time": timezone.localtime(f.prijaven).strftime("%d.%m. %H:%M"), "url": reverse("aktivni:detali", args=[f.pk])}
            for f in fires]


@login_required
@permission_required("aktivni.view_aktivenpozar", raise_exception=True)
def karta(request):
    fires = _fires()
    return render(request, "aktivni/karta.html", {
        "fires": fires, "points": _points(fires), "centre": SKOPJE,
        "active": sum(f.status != AktivenPozar.Status.LIKVIDIRAN for f in fires),
    })


@login_required
@permission_required("aktivni.view_aktivenpozar", raise_exception=True)
def podatoci(request):
    """The map page polls this every 30 seconds: the pins and the list next to the map."""
    fires = _fires()
    html = render_to_string("aktivni/_lista.html", {"fires": fires}, request=request)
    return JsonResponse({"points": _points(fires), "html": html,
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
    return render(request, "aktivni/detali.html", {"fire": fire, "points": _points([fire]),
                                                   "centre": (float(fire.lat), float(fire.lng))})


def _form(request, fire):
    if request.method == "POST":
        form = AktivenPozarForm(request.POST, instance=fire)
        if form.is_valid():
            creating = fire.pk is None
            fire = form.save(commit=False)
            if creating:
                fire.created_by = request.user
            fire.save()
            messages.success(request, "Пожарот е внесен на картата." if creating else "Зачувани се промените.")
            return redirect("aktivni:detali", pk=fire.pk)
    else:
        initial = {}
        if fire.pk is None:
            now = timezone.now()
            duty = on_duty(now)
            initial = {"smena": duty["smena"], "prijaven": now, "rakovodi": duty["rakovodi"]}
        form = AktivenPozarForm(instance=fire, initial=initial)
    centre = (float(fire.lat), float(fire.lng)) if fire.pk else SKOPJE
    return render(request, "aktivni/forma.html", {"form": form, "fire": fire, "centre": centre, "centres": CENTRES,
                                                  "duty": on_duty(fire.prijaven if fire.pk else timezone.now())})


@login_required
def adresa(request):
    """Address of the point the form's pin is on (the form fills it in)."""
    if not (request.user.has_perm("aktivni.add_aktivenpozar") or request.user.has_perm("aktivni.change_aktivenpozar")):
        raise PermissionDenied
    try:
        lat, lng = float(request.GET["lat"]), float(request.GET["lng"])
    except (KeyError, ValueError):
        return JsonResponse({"error": "lat/lng"}, status=400)
    if not (LAT_MIN <= lat <= LAT_MAX and LNG_MIN <= lng <= LNG_MAX):
        return JsonResponse({"error": "outside"}, status=400)
    found = geocode.reverse(lat, lng)
    return JsonResponse(found or {"error": "unavailable"}, status=200 if found else 503)


def _parse_moment(text):
    for fmt in DT_INPUT_FORMATS:
        try:
            return timezone.make_aware(datetime.strptime(text.strip(), fmt))
        except ValueError:
            continue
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
def status(request, pk):
    """One-click buttons: localised now / extinguished now."""
    fire = get_object_or_404(AktivenPozar, pk=pk)
    now = timezone.now()
    step = request.POST.get("status")
    if step == "lokaliziran" and not fire.lokaliziran and not fire.likvidiran:
        fire.lokaliziran = now
        messages.success(request, "Пожарот е означен како локализиран.")
    elif step == "likvidiran" and not fire.likvidiran:
        fire.lokaliziran = fire.lokaliziran or now
        fire.likvidiran = now
        messages.success(request, "Пожарот е означен како ликвидиран. Пополнете го листот за него.")
    else:
        return redirect("aktivni:detali", pk=pk)
    fire.save()
    return redirect("aktivni:detali", pk=pk)


@login_required
@permission_required("aktivni.delete_aktivenpozar", raise_exception=True)
@require_POST
def izbrisi(request, pk):
    fire = get_object_or_404(AktivenPozar, pk=pk)
    text = str(fire)
    fire.delete()
    messages.success(request, f"Избришано: {text}")
    return redirect("aktivni:karta")
