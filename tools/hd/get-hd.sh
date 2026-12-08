#!/bin/bash
# Started by the launcher, with no arguments: download the HD pack named in
# source.json (beside this script), check it, and unpack it as the game's hd
# folder. One at a time; a broken-off download carries on where it stopped.
# Says how far it is in <user dir>/hd-status.json, which the launcher reads:
#   {"state": "downloading|unpacking|done|error", "done": bytes, "total": bytes,
#    "eta": seconds, "fast_done": true when the pack is in place}
# Lives in the app at Contents/Resources/hd/. Uses only what every Mac has.
# HD_LIMIT_RATE=<curl rate, e.g. 20M> slows the download, to test the screen.
HERE="$(cd "$(dirname "$0")" && pwd)"
RES="$(dirname "$HERE")"
field() { /usr/bin/sed -n "s/.*\"$1\": *\"\{0,1\}\([^\",}]*\)\"\{0,1\}.*/\1/p" "$2" | head -1; }
TITLE="$(field title_id "$RES/release.json")"
URL="$(field url "$HERE/source.json")"
TOTAL="$(field bytes "$HERE/source.json")"
SHA="$(field sha256 "$HERE/source.json")"
BASE="${XBOXRECOMP_BUILD_DIR:-$HOME/Library/Application Support/xboxrecomp/builds}"
U="$BASE/$TITLE"
[ -n "$TITLE" ] && [ -n "$URL" ] && [ -d "$U" ] || exit 0
ST="$U/hd-status.json"; ZIP="$U/hd-download.zip"; LOCK="$U/hd-download.pid"
[ -d "$U/hd" ] && { echo '{"state": "done", "fast_done": true}' > "$ST"; exit 0; }
if [ -f "$LOCK" ] && kill -0 "$(cat "$LOCK")" 2>/dev/null; then exit 0; fi
say() { printf '%s\n' "$1" > "$ST.part" && mv "$ST.part" "$ST"; }
fail() { say "{\"state\": \"error\", \"message\": \"$1\", \"fast_done\": false}"; rm -f "$LOCK"; exit 1; }
(
    /usr/bin/curl -L --fail --silent --show-error -C - ${HD_LIMIT_RATE:+--limit-rate "$HD_LIMIT_RATE"} -o "$ZIP" "$URL" 2> "$U/hd-download.log" &
    CURL=$!
    START=$(date +%s); FIRST=$(stat -f%z "$ZIP" 2>/dev/null || echo 0)
    while kill -0 $CURL 2>/dev/null; do
        # The launcher's Cancel: stop, keep what came for next time (curl -C -).
        if [ -f "$U/hd-stop" ]; then
            kill $CURL 2>/dev/null; wait $CURL 2>/dev/null
            rm -f "$U/hd-stop" "$ST" "$LOCK"
            exit 0
        fi
        NOW=$(stat -f%z "$ZIP" 2>/dev/null || echo 0)
        EL=$(( $(date +%s) - START )); ETA=0
        if [ "$EL" -ge 3 ] && [ "$NOW" -gt "$FIRST" ]; then
            ETA=$(( (TOTAL - NOW) * EL / (NOW - FIRST) ))
        fi
        say "{\"state\": \"downloading\", \"done\": $NOW, \"total\": ${TOTAL:-0}, \"eta\": $ETA, \"fast_done\": false}"
        sleep 1
    done
    wait $CURL || fail "The download stopped. Check your internet connection and try again."
    say "{\"state\": \"unpacking\", \"done\": ${TOTAL:-0}, \"total\": ${TOTAL:-0}, \"eta\": 0, \"fast_done\": false}"
    if [ -n "$SHA" ] && [ "$(/usr/bin/shasum -a 256 "$ZIP" | cut -d' ' -f1)" != "$SHA" ]; then
        rm -f "$ZIP"
        fail "The download was damaged. Try again."
    fi
    rm -rf "$U/hd.part"; mkdir -p "$U/hd.part"
    /usr/bin/ditto -x -k "$ZIP" "$U/hd.part" || fail "The HD pack could not be unpacked. Check your free disk space."
    [ -d "$U/hd.part/hd" ] || fail "The HD pack is not laid out as expected."
    mv "$U/hd.part/hd" "$U/hd" && rm -rf "$U/hd.part" "$ZIP"
    say '{"state": "done", "fast_done": true}'
    rm -f "$LOCK"
) > /dev/null 2>&1 &
echo $! > "$LOCK"                        # the worker's own id: this script leaves at once
exit 0
