"""
Address of a map point, from OpenStreetMap's Nominatim service (free, no key).

Asked by our server, not the browser: one request per second at most and a clear User-Agent, as the
Nominatim usage policy requires. Only the coordinates are sent, never the description or anything else.
"""

import http.client
import json
import threading
import time
import urllib.parse
import urllib.request

from django.core.cache import cache

from codebooks.models import Opstina

URL = "https://nominatim.openstreetmap.org/reverse"
USER_AGENT = "BPPZ-Skopje-aktivni-pozari/1.0"
TIMEOUT = 6
_lock = threading.Lock()
_last = [0.0]

# Nominatim keys, most specific first, used when a point has no street.
PLACE_KEYS = ("neighbourhood", "quarter", "suburb", "hamlet", "village", "isolated_dwelling", "locality", "town")


def _fetch(lat, lng):
    query = urllib.parse.urlencode({"format": "jsonv2", "lat": f"{lat:.6f}", "lon": f"{lng:.6f}", "zoom": 18,
                                    "addressdetails": 1, "accept-language": "mk"})
    req = urllib.request.Request(f"{URL}?{query}", headers={"User-Agent": USER_AGENT})
    # shortcut: per-process limit; with several workers the total can briefly exceed 1/s, fine at this traffic.
    with _lock:
        wait = 1.0 - (time.monotonic() - _last[0])
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.monotonic()
    with urllib.request.urlopen(req, timeout=TIMEOUT) as r:  # noqa: S310 (fixed https URL)
        return json.load(r)


def _opstina(address):
    """Municipality code when Nominatim names one of ours ("Општина Центар", "Центар")."""
    names = {o.naziv.casefold(): o.sifra for o in Opstina.objects.filter(sifra__lt=99)}
    for key in ("municipality", "city_district", "county", "suburb", "town", "village", "city"):
        value = (address.get(key) or "").casefold().removeprefix("општина ").strip()
        if value in names:
            return names[value]
    return None


def describe(data):
    """{"adresa": ..., "opstina": ...} from a Nominatim answer."""
    address = data.get("address") or {}
    road = address.get("road") or address.get("pedestrian") or address.get("footway")
    if road:
        text = f"{road} {address['house_number']}" if address.get("house_number") else road
    else:
        text = next((address[k] for k in PLACE_KEYS if address.get(k)), "") or data.get("name") or ""
    return {"adresa": text[:255], "opstina": _opstina(address)}


def reverse(lat, lng):
    """Address near the point, or None when the service is unreachable. Answers are kept for a day."""
    key = f"aktivni:adresa:{lat:.5f}:{lng:.5f}"
    found = cache.get(key)
    if found is None:
        try:
            found = describe(_fetch(lat, lng))
        except (OSError, ValueError, http.client.HTTPException):
            return None
        cache.set(key, found, 24 * 3600)
    return found
