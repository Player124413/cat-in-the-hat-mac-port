#!/bin/bash
# Assemble the HD kit: what the release app needs to make the HD texture pack
# on a player's Mac from their own disc. No game content: the upscaling engine
# (PyTorch and friends, installed for the release's own Python), our scripts,
# and the three models the plan uses, with their licences.
#   tools/hd/make_kit.sh [out dir]        (default release/hd-kit)
# Downloads the Python packages from PyPI. Never starts the game.
set -euo pipefail
ROOT="$HOME/cat-in-the-hat-port"
OUT="${1:-$ROOT/release/hd-kit}"
PY="$ROOT/release/catinthehat/The Cat in the Hat.app/Contents/Resources/python/bin/python3"
[ -x "$PY" ] || { echo "make the release first (no $PY)" >&2; exit 1; }
rm -rf "$OUT"; mkdir -p "$OUT/site-packages" "$OUT/models"
"$PY" -m pip install --quiet --no-compile --target "$OUT/site-packages" \
    torch torchvision spandrel safetensors pillow numpy
# What inference never loads: tests, headers, the compiler-side pieces.
rm -rf "$OUT/site-packages/torch/include" "$OUT/site-packages/torch/test" \
       "$OUT/site-packages/torch/share" "$OUT/site-packages/bin"
find "$OUT/site-packages" -name "__pycache__" -type d -prune -exec rm -rf {} +
cp "$ROOT/tools/hd/make_hd.py" "$ROOT/tools/hd/start-hd.sh" "$ROOT/tools/upscale/upscale.py" \
   "$ROOT/tools/upscale/classify.py" "$ROOT/hd-pack/runtime-tools/blt_keys.py" \
   "$ROOT/hd-pack/runtime-tools/pngio.py" "$OUT/"
chmod 755 "$OUT/start-hd.sh"
for m in pbrify-rplksrd-v3 pbrify-v4 ultrasharp-v2; do
    mkdir -p "$OUT/models/$m"
    cp "$ROOT/tools/upscale/models/$m/$m.safetensors" "$OUT/models/$m/"
done
# Credits: where each model came from and its licence.
{ echo "Upscaling models in this kit (source and licence):"; echo
  awk -F'\t' 'NR>1 && ($1=="pbrify-rplksrd-v3"||$1=="pbrify-v4"||$1=="ultrasharp-v2") { print "  " $1 ": " $4 "  " $6 }' \
      "$ROOT/tools/upscale/models.tsv"
  echo; echo "Engine: PyTorch and torchvision (BSD-3-Clause), spandrel (MIT), safetensors (Apache-2.0),"
  echo "pillow (MIT-CMU), numpy (BSD-3-Clause)."; } > "$OUT/CREDITS.txt"
du -sh "$OUT" "$OUT/site-packages" "$OUT/models"
