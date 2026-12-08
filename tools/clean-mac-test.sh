#!/bin/bash
# Build the game from a disc image or folder with the release app the way a
# player's Mac would: Xcode, the command line tools, Homebrew, /usr/local,
# ~/.cache, ~/.zig and this checkout unreadable (except the release app), and
# xcrun, git, cc, clang, ld, python3, make not runnable; a bare environment
# and a fresh, empty user folder. Never starts the game.
#   tools/clean-mac-test.sh <disc image, zip or folder> [label] [app]
# Prints the builder's last event and the time; the folder is kept in
# $TMPDIR/clean-mac-test/<label> for a look afterwards.
set -uo pipefail
ROOT="$HOME/cat-in-the-hat-port"
SRC="${1:?a disc image, zip or folder}"
LABEL="${2:-run}"
APP="${3:-$ROOT/release/catinthehat/The Cat in the Hat.app}"
OUT="${TMPDIR:-/tmp}/clean-mac-test/$LABEL"
rm -rf "$OUT"; mkdir -p "$OUT/home"
SB="$OUT/profile.sb"
cat > "$SB" <<EOF
(version 1)
(allow default)
(deny file-read* (subpath "/Applications/Xcode.app") (subpath "/Library/Developer") (subpath "/opt/homebrew") (subpath "/usr/local") (subpath "$HOME/.cache") (subpath "$HOME/.zig") (subpath "$ROOT"))
(allow file-read* (subpath "$ROOT/release/catinthehat") (subpath "$ROOT/game") (literal "$ROOT") (literal "$ROOT/release"))
(deny process-exec (literal "/usr/bin/xcrun") (literal "/usr/bin/git") (literal "/usr/bin/cc") (literal "/usr/bin/clang") (literal "/usr/bin/ld") (literal "/usr/bin/python3") (literal "/usr/bin/make"))
EOF
START=$(date +%s)
sandbox-exec -f "$SB" env -i HOME="$OUT/home" PATH=/usr/bin:/bin TMPDIR="$OUT/home" \
    XBOXRECOMP_BUILD_DIR="${TEST_BUILD_DIR:-$OUT/builds}" \
    "$APP/Contents/Resources/bin/xboxrecomp-build" build --source "$SRC" > "$OUT/events.jsonl" 2>&1
CODE=$?
echo "[$LABEL] exit $CODE in $(( $(date +%s) - START )) s"
tail -1 "$OUT/events.jsonl" | cut -c1-600
