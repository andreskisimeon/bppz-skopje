"""
Build the address list the fire form searches when an address is typed (aktivni/map/adresi.json), from the map file
already on this PC (aktivni/map/skopje.pmtiles, made by deploy/fetch_map.py). No internet and no outside service:
run it after every map refresh.

    python deploy/build_addresses.py    # deploy/fetch_map.py runs it by itself after a new map

What goes in:
- streets: every named road, split where the same name is used in places far apart (e.g. "Илинденска" in Skopje
  and in Kumanovo), each part with the village or neighbourhood it is in;
- house numbers: the buildings in OpenStreetMap that have one, put on the nearest named street (within 60 m);
- places: villages, neighbourhoods, and named spots (schools, hospitals, shopping centres...).

Map data © OpenStreetMap contributors, ODbL.
"""

import gzip
import json
import math
import sys
from collections import defaultdict
from pathlib import Path

from pmtiles.reader import MmapSource, Reader

ROOT = Path(__file__).resolve().parent.parent
MAP = ROOT / "aktivni" / "map" / "skopje.pmtiles"
OUT = ROOT / "aktivni" / "map" / "adresi.json"
Z = 15
LAT_MIN, LAT_MAX, LNG_MIN, LNG_MAX = 41.75, 42.25, 21.05, 21.85  # as aktivni.models
NUMBER_TO_STREET_M = 60   # a house number further than this from any named street is left out
SPLIT_M = 1500            # parts of a street name further apart than this are different streets
PLACE_KINDS = {"locality", "neighbourhood", "macrohood", "suburb", "hamlet", "village", "town", "city"}
M_PER_LAT = 111_320.0
M_PER_LNG = M_PER_LAT * math.cos(math.radians(42.0))


def _varint(buf, i):
    shift = result = 0
    while True:
        b = buf[i]
        i += 1
        result |= (b & 0x7F) << shift
        if b < 0x80:
            return result, i
        shift += 7


def _fields(buf):
    """(field number, value) of a protobuf message; length-delimited values as bytes."""
    i, n = 0, len(buf)
    while i < n:
        key, i = _varint(buf, i)
        field, wire = key >> 3, key & 7
        if wire == 0:
            value, i = _varint(buf, i)
        elif wire == 2:
            size, i = _varint(buf, i)
            value, i = buf[i:i + size], i + size
        elif wire == 1:
            value, i = buf[i:i + 8], i + 8
        elif wire == 5:
            value, i = buf[i:i + 4], i + 4
        else:
            raise ValueError(f"protobuf wire type {wire}")
        yield field, value


def _packed(buf):
    i, out = 0, []
    while i < len(buf):
        v, i = _varint(buf, i)
        out.append(v)
    return out


def _value(buf):
    import struct

    for field, v in _fields(buf):
        if field == 1:
            return v.decode("utf-8")
        if field == 2:
            return struct.unpack("<f", v)[0]
        if field == 3:
            return struct.unpack("<d", v)[0]
        if field in (4, 5):
            return v
        if field == 6:
            return (v >> 1) ^ -(v & 1)
        if field == 7:
            return bool(v)
    return None


def _geometry(kind, cmds):
    """Mapbox vector tile geometry -> {"type", "coordinates"} in tile pixels, y down."""
    parts, cur, x, y, i = [], [], 0, 0, 0
    while i < len(cmds):
        cmd, count = cmds[i] & 7, cmds[i] >> 3
        i += 1
        if cmd == 7:  # close path
            if cur:
                cur.append(cur[0])
            continue
        for _ in range(count):
            dx, dy = cmds[i], cmds[i + 1]
            i += 2
            x += (dx >> 1) ^ -(dx & 1)
            y += (dy >> 1) ^ -(dy & 1)
            if cmd == 1:  # move to: a new part
                if cur:
                    parts.append(cur)
                cur = [[x, y]]
            else:
                cur.append([x, y])
    if cur:
        parts.append(cur)
    if kind == 1:
        pts = [p[0] for p in parts]
        return {"type": "Point", "coordinates": pts[0]} if len(pts) == 1 else {"type": "MultiPoint", "coordinates": pts}
    if kind == 2:
        return {"type": "MultiLineString", "coordinates": parts}
    if kind == 3:
        return {"type": "MultiPolygon", "coordinates": [[ring] for ring in parts]}
    return {"type": "Unknown", "coordinates": []}


def decode_tile(buf):
    """The layers of a vector tile: {name: {"extent", "features": [{"properties", "geometry"}]}}."""
    layers = {}
    for field, layer_buf in _fields(buf):
        if field != 3:
            continue
        name, extent, keys, values, raw = "", 4096, [], [], []
        for f, v in _fields(layer_buf):
            if f == 1:
                name = v.decode("utf-8")
            elif f == 2:
                raw.append(v)
            elif f == 3:
                keys.append(v.decode("utf-8"))
            elif f == 4:
                values.append(_value(v))
            elif f == 5:
                extent = v
        features = []
        for feature_buf in raw:
            tags, kind, cmds = [], 0, []
            for f, v in _fields(feature_buf):
                if f == 2:
                    tags = _packed(v)
                elif f == 3:
                    kind = v
                elif f == 4:
                    cmds = _packed(v)
            props = {keys[tags[j]]: values[tags[j + 1]] for j in range(0, len(tags) - 1, 2)}
            features.append({"properties": props, "geometry": _geometry(kind, cmds)})
        layers[name] = {"extent": extent, "features": features}
    return layers


def tile_range():
    n = 2 ** Z

    def x(lng):
        return int((lng + 180) / 360 * n)

    def y(lat):
        r = math.radians(lat)
        return int((1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * n)

    return range(x(LNG_MIN), x(LNG_MAX) + 1), range(y(LAT_MAX), y(LAT_MIN) + 1)


def to_ll(tx, ty, px, py, extent):
    n = 2 ** Z
    lng = (tx + px / extent) / n * 360 - 180
    lat = math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * (ty + py / extent) / n))))
    return lat, lng


def lines_of(geom):
    t, c = geom["type"], geom["coordinates"]
    if t == "LineString":
        return [c]
    if t == "MultiLineString":
        return c
    return []


def rings_of(geom):
    t, c = geom["type"], geom["coordinates"]
    if t == "Polygon":
        return [c[0]]
    if t == "MultiPolygon":
        return [p[0] for p in c]
    if t == "Point":
        return [[c]]
    return []


def name_of(props):
    """The Macedonian name: the Cyrillic one when the map has it."""
    name = (props.get("name:mk") or props.get("name") or "").strip()
    latin = (props.get("name:en") or "").strip()
    if not name:
        name, latin = latin, ""
    return name, (latin if latin != name else "")


def dist_m(a, b):
    return math.hypot((a[0] - b[0]) * M_PER_LAT, (a[1] - b[1]) * M_PER_LNG)


def seg_dist_m(p, a, b):
    ax, ay = (a[1] - p[1]) * M_PER_LNG, (a[0] - p[0]) * M_PER_LAT
    bx, by = (b[1] - p[1]) * M_PER_LNG, (b[0] - p[0]) * M_PER_LAT
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0.0 if L == 0 else max(0.0, min(1.0, -(ax * dx + ay * dy) / L))
    return math.hypot(ax + t * dx, ay + t * dy)


def main():
    reader = Reader(MmapSource(open(MAP, "rb")))
    xs, ys = tile_range()
    segments = defaultdict(list)   # grid cell -> [(name, a, b)]
    street_pts = defaultdict(list)  # name -> [(lat, lng)]
    latin = {}
    buildings = []                  # (housenumber, (lat, lng))
    places = {}                     # (name, rounded point) -> entry
    cell = 0.002

    def cell_of(p):
        return int(p[0] / cell), int(p[1] / cell)

    for tx in xs:
        for ty in ys:
            data = reader.get(Z, tx, ty)
            if not data:
                continue
            if data[:2] == b"\x1f\x8b":
                data = gzip.decompress(data)
            tile = decode_tile(data)
            for f in tile.get("roads", {}).get("features", []):
                name, lat_name = name_of(f["properties"])
                if not name:
                    continue
                if lat_name:
                    latin.setdefault(name, lat_name)
                ext = tile["roads"].get("extent", 4096)
                for line in lines_of(f["geometry"]):
                    pts = [to_ll(tx, ty, x, y, ext) for x, y in line]
                    street_pts[name].extend(pts[:: max(1, len(pts) // 8)] + [pts[-1]])
                    for a, b in zip(pts, pts[1:]):
                        for c in {cell_of(a), cell_of(b)}:
                            segments[c].append((name, a, b))
            for f in tile.get("buildings", {}).get("features", []):
                num = str(f["properties"].get("addr_housenumber") or "").strip()
                if not num:
                    continue
                ext = tile["buildings"].get("extent", 4096)
                ring = max(rings_of(f["geometry"]), key=len, default=None)
                if not ring:
                    continue
                pts = [to_ll(tx, ty, x, y, ext) for x, y in ring]
                buildings.append((num, (sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts))))
            for layer in ("places", "pois"):
                lay = tile.get(layer)
                if not lay:
                    continue
                for f in lay["features"]:
                    if f["geometry"]["type"] != "Point":
                        continue
                    name, lat_name = name_of(f["properties"])
                    kind = f["properties"].get("kind", "")
                    if not name or (layer == "places" and kind not in PLACE_KINDS):
                        continue
                    p = to_ll(tx, ty, *f["geometry"]["coordinates"], lay.get("extent", 4096))
                    key = (name, round(p[0], 3), round(p[1], 3))
                    places.setdefault(key, {"n": name, "l": lat_name, "k": kind, "p": p,
                                            "place": layer == "places"})

    # Villages and neighbourhoods, to tell apart streets with the same name.
    areas = [v for v in places.values() if v["place"]]

    def area_near(p, own=""):
        near = [a for a in areas if a["n"] != own]
        best = min(near, key=lambda a: dist_m(a["p"], p), default=None)
        return best["n"] if best and dist_m(best["p"], p) < 4000 else ""

    # Split each street name into parts that are far apart.
    streets = []
    index = {}  # name -> list of street indexes
    for name, pts in street_pts.items():
        parts = []
        for p in pts:
            for part in parts:
                if any(dist_m(p, q) < SPLIT_M for q in part[-40:]):
                    part.append(p)
                    break
            else:
                parts.append([p])
        for part in parts:
            # the point of the street nearest its middle
            c = (sum(p[0] for p in part) / len(part), sum(p[1] for p in part) / len(part))
            mid = min(part, key=lambda p: dist_m(p, c))
            index.setdefault(name, []).append(len(streets))
            streets.append({"n": name, "l": latin.get(name, ""), "p": mid, "pts": part, "nums": {}})

    def street_for(name, p):
        ids = index.get(name, [])
        return min(ids, key=lambda i: min(dist_m(p, q) for q in streets[i]["pts"]), default=None)

    kept = 0
    for num, p in buildings:
        c = cell_of(p)
        best, best_d = None, NUMBER_TO_STREET_M
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for name, a, b in segments.get((c[0] + dx, c[1] + dy), ()):
                    d = seg_dist_m(p, a, b)
                    if d < best_d:
                        best, best_d = name, d
        if best:
            i = street_for(best, p)
            if i is not None:
                streets[i]["nums"].setdefault(num, p)
                kept += 1

    def r(p):
        return [round(p[0], 5), round(p[1], 5)]

    out = {
        "source": f"OpenStreetMap via {MAP.name}",
        "streets": [[s["n"], s["l"], area_near(s["p"], s["n"]), r(s["p"]),
                     {k: r(v) for k, v in sorted(s["nums"].items())}] for s in streets],
        "places": [[v["n"], v["l"], v["k"], area_near(v["p"], v["n"]), r(v["p"])] for v in sorted(places.values(), key=lambda v: v["n"])],
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(f"{len(streets)} streets, {kept} of {len(buildings)} house numbers, {len(out['places'])} places "
          f"-> {OUT} ({OUT.stat().st_size // 1024} KB)", file=sys.stderr)


if __name__ == "__main__":
    main()
