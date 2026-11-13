#!/bin/sh
# Keeps the free Render demo from sleeping: Render stops a free site after 15 minutes without visitors,
# so open the site's own public address every 10 minutes. /robots.txt never touches the database,
# so the Neon database can still pause when nobody works. Runs only on Render (RENDER_EXTERNAL_URL is
# set by Render) in a demo installation; KEEP_AWAKE=0 turns it off.
[ -n "$RENDER_EXTERNAL_URL" ] && [ "$DEMO_MODE" = "1" ] && [ "${KEEP_AWAKE:-1}" = "1" ] || exit 0
echo "keep_awake: opening $RENDER_EXTERNAL_URL/robots.txt every 10 minutes."
while sleep 600; do
  python -c "import sys, urllib.request; urllib.request.urlopen(sys.argv[1], timeout=30).read()" \
    "$RENDER_EXTERNAL_URL/robots.txt" >/dev/null 2>&1 || echo "keep_awake: no answer, trying again in 10 minutes."
done
