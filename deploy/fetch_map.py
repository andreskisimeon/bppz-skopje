"""
Cut the map of Skopje out of the free OpenStreetMap build of Protomaps (https://docs.protomaps.com/basemaps/downloads),
so the fire map works on the brigade PC without internet. Run once with internet, e.g. once a year to refresh:

    python deploy/fetch_map.py                      # newest build -> aktivni/map/skopje.pmtiles
    python deploy/fetch_map.py 20261130.pmtiles     # a given build

Only the tiles inside the box the fire form accepts (aktivni.models LAT/LNG limits) are downloaded, zoom 0-15
(the map zooms in further by enlarging zoom 15). Then the list of addresses the fire form searches is rebuilt from
the new map (deploy/build_addresses.py). Map data © OpenStreetMap contributors, ODbL.
"""

import gzip
import json
import math
import sys
import threading
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path

from pmtiles.reader import Reader
from pmtiles.tile import Compression, TileType, zxy_to_tileid
from pmtiles.writer import Writer

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "aktivni" / "map" / "skopje.pmtiles"
BUILDS = "https://build-metadata.protomaps.dev/builds.json"
BASE = "https://build.protomaps.com/"
LAT_MIN, LAT_MAX, LNG_MIN, LNG_MAX = 41.75, 42.25, 21.05, 21.85  # as aktivni.models
MAX_ZOOM = 15
AGENT = "BPPZ-Skopje-map-extract/1.0"  # the server refuses Python's default User-Agent


def tile_range(z):
    n = 2 ** z

    def x(lng):
        return int((lng + 180) / 360 * n)

    def y(lat):
        r = math.radians(lat)
        return int((1 - math.log(math.tan(r) + 1 / math.cos(r)) / math.pi) / 2 * n)

    return range(x(LNG_MIN), x(LNG_MAX) + 1), range(y(LAT_MAX), y(LAT_MIN) + 1)


def main():
    builds = urllib.request.Request(BUILDS, headers={"User-Agent": AGENT})
    key = sys.argv[1] if len(sys.argv) > 1 else json.load(urllib.request.urlopen(builds, timeout=60))[-1]["key"]
    url = BASE + key
    lock = threading.Lock()

    @lru_cache(maxsize=4096)
    def get_bytes(offset, length):
        req = urllib.request.Request(url, headers={"Range": f"bytes={offset}-{offset + length - 1}",
                                                   "User-Agent": AGENT})
        for attempt in range(5):
            try:
                with urllib.request.urlopen(req, timeout=60) as r:
                    return r.read()
            except OSError:
                if attempt == 4:
                    raise
        return b""

    reader = Reader(get_bytes)
    header = reader.header()
    metadata = reader.metadata()
    wanted = [(z, x, y) for z in range(MAX_ZOOM + 1) for xs, ys in [tile_range(z)] for x in xs for y in ys]
    print(f"{key}: {len(wanted)} tiles, zoom 0-{MAX_ZOOM}")
    tiles = {}

    def fetch(zxy):
        data = reader.get(*zxy)
        if data:
            with lock:
                tiles[zxy_to_tileid(*zxy)] = data

    with ThreadPoolExecutor(max_workers=16) as pool:
        for i, _ in enumerate(pool.map(fetch, wanted), 1):
            if i % 500 == 0:
                print(f"  {i}/{len(wanted)}")

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "wb") as f:
        writer = Writer(f)
        for tile_id in sorted(tiles):
            writer.write_tile(tile_id, tiles[tile_id])
        writer.finalize(
            {"tile_type": TileType.MVT, "tile_compression": header["tile_compression"],
             "min_zoom": 0, "max_zoom": MAX_ZOOM,
             "min_lon_e7": int(LNG_MIN * 1e7), "min_lat_e7": int(LAT_MIN * 1e7),
             "max_lon_e7": int(LNG_MAX * 1e7), "max_lat_e7": int(LAT_MAX * 1e7),
             "center_zoom": 12, "center_lon_e7": int(21.4314 * 1e7), "center_lat_e7": int(41.9965 * 1e7)},
            {**metadata, "description": f"Skopje, cut from Protomaps build {key}", "source_build": key},
        )
    assert header["tile_compression"] in (Compression.GZIP, Compression.NONE), header["tile_compression"]
    print(f"written {OUT} ({OUT.stat().st_size / 1e6:.1f} MB, {len(tiles)} tiles)")

    # The addresses the fire form finds when one is typed come from this map: rebuild them too.
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import build_addresses

    build_addresses.main()


if __name__ == "__main__":
    main()
