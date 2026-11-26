"""A finished fire opens a new П-1 / П-2 with its place and times filled in; saving the sheet links it to the fire."""

from .models import AktivenPozar

# Fire field -> sheet field.
P1_FIELDS = {"adresa": "ulica_broj", "opstina_id": "opstina", "prijaven": "prijava_primena",
             "lokaliziran": "pozar_lokaliziran", "likvidiran": "pozar_likvidiran"}
P2_FIELDS = {"adresa": "pobliska_lokacija", "opstina_id": "opstina", "prijaven": "vreme_prijavuvanje",
             "lokaliziran": "vreme_lokaliziranje", "likvidiran": "vreme_likvidiranje"}


def _fire(request, app):
    try:
        pk = int(request.GET.get("aktiven", ""))
    except ValueError:
        return None
    if not request.user.has_perm("aktivni.view_aktivenpozar"):
        return None
    return AktivenPozar.objects.filter(pk=pk, **{f"{app}__isnull": True}).first()


def initial_from_fire(request, app):
    """Initial values for a new sheet opened from a fire (?aktiven=<pk>), and the fire itself."""
    fire = _fire(request, app)
    if fire is None:
        return {}, None
    fields = P2_FIELDS if app == "p2" else P1_FIELDS
    return {sheet: getattr(fire, attr) for attr, sheet in fields.items() if getattr(fire, attr) not in (None, "")}, fire


def link_fire(request, app, sheet):
    fire = _fire(request, app)
    if fire is not None:
        setattr(fire, app, sheet)
        fire.save(update_fields=[app, "updated_at"])
