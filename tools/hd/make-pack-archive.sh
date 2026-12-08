#!/bin/bash
# Put the HD pack this Mac plays with into one file the app can download:
# the texture packs under hd-pack/packs (and, with --movies, hd-movies/FMV),
# laid out as the game's hd folder, stored (PNG and MP4 do not compress).
# Writes release/hd-pack/cat-hd-pack.zip and source.json beside it, with the
# size and SHA-256 the app checks. Fill in "url" once the zip is hosted.
#
# THE ZIP IS MADE FROM THE GAME'S ART. This script only makes it, here.
# Where it is hosted, and by whom, is the owner's decision and action.
set -euo pipefail
ROOT="$HOME/cat-in-the-hat-port"
OUT="$ROOT/release/hd-pack"
STAGE="$OUT/stage/hd"
rm -rf "$OUT"; mkdir -p "$STAGE/FMV"
for d in "$ROOT"/hd-pack/packs/*/; do
    cp -c -R "$d" "$STAGE/$(basename "$d")"
done
find "$STAGE" -name "PACK.csv" -delete
# Textures only, unless asked: --movies adds the HD movies (the studio logos
# and the trailer among them), which the owner chose to leave out 2026-11-26.
if [ "${1:-}" = "--movies" ]; then
    cp -c "$ROOT"/hd-movies/FMV/*.mp4 "$STAGE/FMV/"
    : > "$STAGE/FMV/.movies"             # tells the game the pack has movies
else
    rmdir "$STAGE/FMV"
fi
( cd "$OUT/stage" && /usr/bin/zip -q -0 -r -X "$OUT/cat-hd-pack.zip" hd )
rm -rf "$OUT/stage"
BYTES=$(stat -f%z "$OUT/cat-hd-pack.zip")
SHA=$(shasum -a 256 "$OUT/cat-hd-pack.zip" | cut -d' ' -f1)
cat > "$OUT/source.json" <<JSON
{
  "url": "",
  "bytes": $BYTES,
  "sha256": "$SHA"
}
JSON
ls -la "$OUT"; cat "$OUT/source.json"
