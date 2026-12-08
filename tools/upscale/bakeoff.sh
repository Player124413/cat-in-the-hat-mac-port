#!/bin/bash
# Run every model over the bake-off inputs, one model at a time.
# Usage: tools/upscale/bakeoff.sh [model ...]     (default: all installed)
# Output: hd-pack/bakeoff/out/<model>/<set>/..., timing in hd-pack/bakeoff/timing.log
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/../.." && pwd)"
PY="$HERE/.venv/bin/python"
IN="$ROOT/hd-pack/bakeoff/inputs"
OUT="$ROOT/hd-pack/bakeoff/out"
LOG="$ROOT/hd-pack/bakeoff/timing.log"
models=("$@")
[ ${#models[@]} -eq 0 ] && models=($("$PY" -I "$HERE/upscale.py" --list))
for m in "${models[@]}"; do
  for set in ${SETS:-r24 textures synthetic dumps}; do
    echo "== $m $set $(date +%H:%M:%S)"
    "$PY" -I "$HERE/upscale.py" -m "$m" --duty "${DUTY:-0.75}" "$IN/$set" -o "$OUT/$m/$set" 2>&1 \
      | grep --line-buffered -v -e meshgrid -e '_VF.meshgrid' | tee /dev/stderr | grep --line-buffered '^done:' | sed "s/^/$m	$set	/" >> "$LOG"
  done
done
