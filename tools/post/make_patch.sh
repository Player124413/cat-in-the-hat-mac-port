#!/bin/bash
# Make patches/0008-post-processing-chain.patch: the post chain's change to
# recompose/src, as a/ b/ paths relative to recompose (git -C recompose apply).
# The base is the snapshot taken before the change, patches/drafts/post/pre-0008.
set -euo pipefail
ROOT="$HOME/cat-in-the-hat-port"
BASE=$ROOT/patches/drafts/post/pre-0008
OUT=${1:-$ROOT/patches/0008-post-processing-chain.patch}
FILES="src/config/recomp_config.c src/config/recomp_config.h src/d3d/CMakeLists.txt
src/d3d/d3d8_device.c src/d3d/d3d8_display.c src/d3d/d3d8_vsh.c src/d3d/d3d8_vsh.h
src/d3d/d3d8_post.c src/d3d/d3d8_post.h src/d3d/d3d8_post.hlsl src/d3d/d3d8_post_hlsl.h"
: > "$OUT"
for f in $FILES; do
  cmp -s "$BASE/$f" "$ROOT/recompose/$f" 2>/dev/null && continue
  echo "diff --git a/$f b/$f" >> "$OUT"
  if [ -e "$BASE/$f" ]; then a="$BASE/$f"; la="a/$f"
  else a=/dev/null; la=/dev/null; echo "new file mode 100644" >> "$OUT"; fi
  # diff exits 1 when the files differ
  diff -u --label "$la" --label "b/$f" "$a" "$ROOT/recompose/$f" >> "$OUT" || [ $? -eq 1 ]
done
# Nothing else under src may differ from the base.
extra=$(diff -rq "$BASE/src" "$ROOT/recompose/src" | grep -v -F -e d3d8_post \
  -e config/recomp_config. -e d3d/CMakeLists.txt -e d3d8_device.c -e d3d8_display.c -e d3d8_vsh. || true)
[ -z "$extra" ] || { echo "other changes under src:"; echo "$extra"; }
echo "wrote $OUT ($(wc -l < "$OUT") lines)"
