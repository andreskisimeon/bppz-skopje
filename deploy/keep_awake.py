"""Open the site's own address once, but only during the hours set in KEEP_AWAKE_HOURS (Skopje time).

KEEP_AWAKE_HOURS="6-24" means from 06:00 until midnight. Outside those hours nothing is opened, so Render
puts the free site to sleep about 15 minutes later.
"""
import os
import sys
import urllib.request
from datetime import datetime
from zoneinfo import ZoneInfo


def in_hours(hour, spec):
    start, end = (int(x) for x in spec.split("-"))
    return start <= hour < end if start <= end else hour >= start or hour < end


def main():
    hour = datetime.now(ZoneInfo("Europe/Skopje")).hour
    if not in_hours(hour, os.environ.get("KEEP_AWAKE_HOURS", "6-24")):
        return
    urllib.request.urlopen(sys.argv[1], timeout=30).read()


if __name__ == "__main__":
    main()
