#!/bin/bash
# Download the bake-off models listed in models.tsv into models/<id>/, verify the
# sha256 against the value OpenModelDB records, and convert .pth to .safetensors
# with torch.load(weights_only=True) in an isolated interpreter.
# Usage: tools/upscale/fetch_models.sh [id ...]   (no ids = all)
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
PY="$HERE/.venv/bin/python"
MODELS="$HERE/models"
mkdir -p "$MODELS"
want=" $* "
grep -v '^#' "$HERE/models.tsv" | while IFS=$'\t' read -r id file sha lic omdb url; do
  [ -z "$id" ] && continue
  if [ $# -gt 0 ] && [[ "$want" != *" $id "* ]]; then continue; fi
  dir="$MODELS/$id"
  final="$dir/$id.safetensors"
  if [ -f "$final" ]; then echo "have $id"; continue; fi
  mkdir -p "$dir"
  dl="$dir/$file"
  if [ ! -f "$dl" ]; then
    echo "downloading $id from $url"
    curl -L --fail --silent --show-error --proto '=https' -o "$dl.part" "$url"
    mv "$dl.part" "$dl"
  fi
  got=$(shasum -a 256 "$dl" | awk '{print $1}')
  if [ "$got" != "$sha" ]; then
    echo "CHECKSUM MISMATCH for $id: got $got expected $sha; quarantining" >&2
    mv "$dl" "$dl.BAD"
    continue
  fi
  echo "ok $id sha256=$got size=$(stat -f %z "$dl")"
  case "$file" in
    *.safetensors) cp "$dl" "$final" ;;
    *.pth) (cd "$HERE" && "$PY" -I "$HERE/convert_model.py" "$dl" "$final") ;;
    *) echo "unknown type $file" >&2 ;;
  esac
done
