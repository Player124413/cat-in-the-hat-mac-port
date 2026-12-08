#!/bin/bash
# Started by the launcher when it opens, with no arguments: ask the site
# whether a newer version of the app exists, at most once a day, and leave
# the answer where the launcher reads it.
#
#   <user dir>/update.txt       two lines, the newer version and where to get
#                               it; absent when this copy is the newest
#   <user dir>/update-checked   this copy's version, written at each check;
#                               its age is the once-a-day limit
#   <user dir>/update-off       made by About > Check for updates: no check
#
# The question carries this app's version, the macOS version number and
# whether the game has been built yet, and nothing else: no identifier,
# nothing about the Mac, the disc or the game. The site counts them per day
# (site/worker.js, /cat-in-the-hat/version), which is how we know how many
# copies are in use and on which macOS. The privacy page says so.
#
# Lives in the app at Contents/Resources/update/. Uses only what every Mac
# has. Never waits long and never fails loudly: no network means no answer.
#   UPDATE_CHECK_URL=<address>   asks there instead (a test)
#   UPDATE_CHECK_NOW=1           ignores the once-a-day limit (a test)
HERE="$(cd "$(dirname "$0")" && pwd)"
RES="$(dirname "$HERE")"
URL="${UPDATE_CHECK_URL:-https://pushbackgames.com/cat-in-the-hat/version}"
field() { /usr/bin/sed -n "s/.*\"$1\": *\"\{0,1\}\([^\",}]*\)\"\{0,1\}.*/\1/p" "$2" | head -1; }
TITLE="$(field title_id "$RES/release.json")"
VERSION="$(field version "$RES/release.json")"
BASE="${XBOXRECOMP_BUILD_DIR:-$HOME/Library/Application Support/xboxrecomp/builds}"
U="$BASE/$TITLE"
[ -n "$TITLE" ] && [ -n "$VERSION" ] || exit 0
/bin/mkdir -p "$U" 2>/dev/null || exit 0
[ -e "$U/update-off" ] && { /bin/rm -f "$U/update.txt"; exit 0; }

# Once a day; at once after the app itself changed version.
STAMP="$U/update-checked"
if [ -z "$UPDATE_CHECK_NOW" ] && [ "$(/bin/cat "$STAMP" 2>/dev/null)" = "$VERSION" ] &&
   [ -n "$(/usr/bin/find "$STAMP" -mmin -1200 2>/dev/null)" ]; then
    exit 0
fi

OS="$(/usr/bin/sw_vers -productVersion 2>/dev/null)"
BUILT=0; [ -f "$U/build.json" ] && BUILT=1
# The owner's own Macs say so, to be counted apart from the public's
# (a file the owner makes by hand; nobody else has it).
OWN=""; [ -e "$HOME/Library/Application Support/xboxrecomp/own" ] && OWN=1
ANSWER="$(/usr/bin/curl -fsS -m 8 -A "CatInTheHatMacPort/$VERSION" --get \
    --data-urlencode "v=$VERSION" --data-urlencode "os=$OS" --data "built=$BUILT" ${OWN:+--data "own=1"} \
    "$URL" 2>/dev/null)" || exit 0
printf '%s\n' "$VERSION" > "$STAMP"

LATEST="$(printf '%s\n' "$ANSWER" | /usr/bin/sed -n 's/^latest=//p' | head -1)"
WHERE="$(printf '%s\n' "$ANSWER" | /usr/bin/sed -n 's/^url=//p' | head -1)"
# Only a plain version name and an address on our own site are believed.
case "$LATEST" in ""|*[!A-Za-z0-9._-]*) /bin/rm -f "$U/update.txt"; exit 0;; esac
case "$WHERE" in https://pushbackgames.com/*) ;; *) WHERE="https://pushbackgames.com/cat-in-the-hat/";; esac
case "$WHERE" in *[!A-Za-z0-9._~:/?#=\&%+-]*) WHERE="https://pushbackgames.com/cat-in-the-hat/";; esac

# Newer means a higher number (v0.10 is above v0.9); with the same number,
# a plain version is above a "-test" one. Anything else is not newer.
NEWER="$(/usr/bin/awk -v a="$LATEST" -v b="$VERSION" 'BEGIN {
    sub(/^[vV]/, "", a); sub(/^[vV]/, "", b)
    na = a; sub(/[^0-9.].*$/, "", na); nb = b; sub(/[^0-9.].*$/, "", nb)
    if (na == "" || nb == "") { print 0; exit }
    ta = (a != na); tb = (b != nb)
    n = split(na, x, "."); m = split(nb, y, "."); k = n > m ? n : m
    for (i = 1; i <= k; i++) {
        p = (i <= n ? x[i] : 0) + 0; q = (i <= m ? y[i] : 0) + 0
        if (p > q) { print 1; exit }
        if (p < q) { print 0; exit }
    }
    print (tb && !ta) ? 1 : 0
}')"
if [ "$NEWER" = "1" ]; then
    printf '%s\n%s\n' "$LATEST" "$WHERE" > "$U/update.txt.part" && /bin/mv "$U/update.txt.part" "$U/update.txt"
else
    /bin/rm -f "$U/update.txt"
fi
exit 0
