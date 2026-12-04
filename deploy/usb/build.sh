#!/bin/bash
# Build the files to copy onto the Ubuntu Server 24.04 installer USB stick (docs/USB_INSTALL.md):
#   bash deploy/usb/build.sh [output folder]      -> <output>/autoinstall.yaml and <output>/bppz/...
# The project is taken from the last commit (git archive), without the demo/reference material and tests.
set -euo pipefail
ROOT=$(cd "$(dirname "$0")/../.." && pwd)
OUT=${1:-$ROOT/dist/usb}
mkdir -p "$OUT/bppz/bin"
cd "$ROOT"
git archive --format=tar.gz -o "$OUT/bppz/bppz-skopje.tar.gz" HEAD -- . \
  ':(exclude)reference' ':(exclude)tests' ':(exclude)Dokumenti' ':(exclude)*.zip'
cp deploy/usb/autoinstall.yaml "$OUT/"
cp deploy/usb/bppz-firstboot.service "$OUT/bppz/"
cp deploy/usb/bin/* "$OUT/bppz/bin/"
cp docs/USB_INSTALL.md "$OUT/bppz/UPATSTVO-USB.md"
cp deploy/usb/KOMANDI.txt "$OUT/bppz/KOMANDI.txt"
echo "$(git rev-parse --short HEAD) $(date '+%Y-%m-%d')" > "$OUT/bppz/VERSION"
(cd "$OUT" && find . -type f | sort)
echo "Copy everything in $OUT onto the Ubuntu USB stick (root of the stick)."
