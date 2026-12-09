#!/usr/bin/env bash
# Prepare an Android build tree from the port's patch and title sources.
# Usage: tools/android/prepare_recompose.sh [destination]
set -euo pipefail

ROOT=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
DEST=${1:-"$ROOT/build/recompose-android"}
BASE=aff709ac69e35d4b66b614d07ae90714f80791fd

if [[ -e "$DEST" ]]; then
    echo "prepare_recompose: $DEST already exists; refusing to overwrite it" >&2
    exit 1
fi

mkdir -p "$(dirname "$DEST")"
git clone --filter=blob:none https://github.com/Joshspeakman/recompose.git "$DEST"
git -C "$DEST" fetch --depth 1 origin "$BASE"
git -C "$DEST" checkout --detach "$BASE"
git -C "$DEST" apply --index "$ROOT/patches/android/recompose-android-changes.patch"
mkdir -p "$DEST/titles/catinthehat"
cp -a "$ROOT/title/catinthehat/." "$DEST/titles/catinthehat/"
# Upstream ignores titles/: build_apk.py and make_kit.py select the title's
# files with git ls-files, so copying them alone would produce an empty recipe.
git -C "$DEST" add -f titles/catinthehat
cp "$ROOT/tools/android/verify_apk.py" "$ROOT/tools/android/test_build_apk_stubs.py" \
   "$DEST/tools/android/"
git -C "$DEST" submodule update --init --depth 1

printf '\nPrepared %s at %s.\n' "$DEST" "$(git -C "$DEST" rev-parse --short HEAD)"
printf 'Build the APK from that tree with tools/android/build_apk.py; see docs/android.md.\n'
