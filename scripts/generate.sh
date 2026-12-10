#!/usr/bin/env bash
# Render every Madinah Mushaf page for one edition with NedaaDevs/quran-image-generator.
#
# Usage: scripts/generate.sh <v2|v4> [WORK_DIR] [WIDTH]
#   v2        QCF V2 page fonts (edition qcf-v2)
#   v4        QPC V4 tajweed page fonts (edition qpc-v4-tajweed)
#   WORK_DIR  where the generator is cloned and run (default: ./work, gitignored)
#   WIDTH     page width in pixels (default: 1352)
#
# The generator (MIT) is used as an external tool, unmodified, at a pinned commit; nothing from it is
# copied into this repository. Its release "assets" hold the page fonts and the QUL layout databases;
# their sha256 are checked before use. Needs git, curl, unzip, shasum and Bun.
set -euo pipefail

VERSION=${1:?usage: scripts/generate.sh <v2|v4> [WORK_DIR] [WIDTH]}
WORK=${2:-work}
WIDTH=${3:-1352}
UPSTREAM=https://github.com/NedaaDevs/quran-image-generator.git
COMMIT=6053730208877d96e03ec5b564278e53e34d1ff0
ASSETS=https://github.com/NedaaDevs/quran-image-generator/releases/download/assets
SRC="$WORK/quran-image-generator"

sha_of() {
  case "$1" in
    common.zip) echo 1e5a3bf8f6d2fa3611b455c7b189b98f1eb43a8f365ce1a5ba2bb6345652a435 ;;
    v2.zip)     echo 90f0ff89515e149a56a9774574324ac9fcf1296f615def6ab0f15f61dfe7a4d5 ;;
    v4.zip)     echo 932ccce754504dbea5068d8b5847bbf9b6c6204880c79192e1ab102aadee8b94 ;;
  esac
}

if [ ! -d "$SRC/.git" ]; then
  git clone --quiet "$UPSTREAM" "$SRC"
fi
git -C "$SRC" -c advice.detachedHead=false checkout --quiet "$COMMIT"

mkdir -p "$SRC/_assets" "$SRC/data"
for zip in common.zip "$VERSION.zip"; do
  [ -f "$SRC/_assets/$zip" ] || curl -sSfL -o "$SRC/_assets/$zip" "$ASSETS/$zip"
  echo "$(sha_of "$zip")  $SRC/_assets/$zip" | shasum -a 256 -c --quiet
  unzip -q -o "$SRC/_assets/$zip" -d "$SRC/data"
done

cd "$SRC"
bun install --frozen-lockfile --ignore-scripts >/dev/null
# "center" centres the short opening pages (1 and 2) as in the print.
bun src/cli.ts 1 604 "$WIDTH" page "$VERSION" center

OUT="output/$VERSION/$WIDTH/png"
echo "rendered: $(ls "$OUT"/light/pages/*.png | wc -l) pages in $SRC/$OUT"
