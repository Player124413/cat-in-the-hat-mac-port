#!/bin/bash
# Started by the launcher, with no arguments: make the HD texture pack for the
# game this release built, in the background, unless it is done or already
# being made. Lives in the app at Contents/Resources/hd/.
HERE="$(cd "$(dirname "$0")" && pwd)"
RES="$(dirname "$HERE")"
TITLE="$(/usr/bin/sed -n 's/.*"title_id": *"\([0-9A-Fa-f]*\)".*/\1/p' "$RES/release.json" | head -1)"
EXE="$(/usr/bin/sed -n 's/.*"exe": *"\([^"]*\)".*/\1/p' "$RES/release.json" | head -1)"
BASE="${XBOXRECOMP_BUILD_DIR:-$HOME/Library/Application Support/xboxrecomp/builds}"
USERDIR="$BASE/$TITLE"
[ -n "$TITLE" ] && [ -d "$USERDIR/game/data" ] || exit 0
[ -f "$USERDIR/hd/status.json" ] && /usr/bin/grep -q '"state": "done"' "$USERDIR/hd/status.json" && exit 0
mkdir -p "$USERDIR/hd"
PYTHONPATH="$HERE/site-packages" PYTHONDONTWRITEBYTECODE=1 /usr/bin/nohup "$RES/python/bin/python3" \
    "$HERE/make_hd.py" "$USERDIR/game/data" "$USERDIR/hd" --pause-while "$EXE" \
    >> "$USERDIR/hd.log" 2>&1 &
exit 0
