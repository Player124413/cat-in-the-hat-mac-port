#!/bin/bash
# From the Recompose clone's committed state to a signed, notarised disk image:
#   make the release, put the HD downloader and our icon in it, sign, build the image
#   with its background, notarise, staple; then staple the app, rebuild the
#   image around it and notarise that one, so both carry their ticket.
# Needs: the Developer ID in the Keychain, the notary profile cat-notary,
# release/hd-pack/source.json (tools/hd/make-pack-archive.sh), release/art (icon and background).
# Never starts the game. No game content goes in.
#   tools/package-release.sh <version>
set -euo pipefail
ROOT="$HOME/cat-in-the-hat-port"
VER="${1:?version, e.g. v0.3-test}"
ID="Developer ID Application: Johnathon Debrey (7GUWP686TF)"
APP="$ROOT/release/catinthehat/The Cat in the Hat.app"
DMG="$ROOT/release/Cat-in-the-Hat-Mac-Port.dmg"
source "$ROOT/env.sh" >/dev/null
export PATH="/opt/homebrew/bin:$PATH"
cd "$ROOT/recompose"
python3 -m tools.release.make_release config/releases/catinthehat.json --out ../release/catinthehat \
    --work ../release/work --cache ../release/downloads --version "$VER" > ../release/make_release.log 2>&1
R="$APP/Contents/Resources"
# The HD pack is a download: the app carries only the downloader and where
# the pack is (release/hd-pack/source.json: url, bytes, sha256; made by
# tools/hd/make-pack-archive.sh, the url filled in once the zip is hosted).
# With no url the app offers no HD.
mkdir -p "$R/hd"
cp "$ROOT/tools/hd/get-hd.sh" "$R/hd/"
cp "$ROOT/release/hd-pack/source.json" "$R/hd/"
chmod 755 "$R/hd/get-hd.sh"
# The update check: the launcher starts this when it opens (patch 0059). It
# asks pushbackgames.com for the newest version, at most once a day.
mkdir -p "$R/update"
cp "$ROOT/tools/update/check-update.sh" "$R/update/"
chmod 755 "$R/update/check-update.sh"
# The launcher's pictures (the owner's own art): Contents/Resources/art.
mkdir -p "$R/art"
cp "$ROOT/docs/design-refs/launcher-v1/assets/"{logo,backdrop,preset-original,preset-recommended,preset-maximum,hd-before,hd-after}.png "$R/art/"
# The windows' icon while running: 256x256 RGBA, raw (RECOMP_WINDOW_ICON).
"$ROOT/.venv/bin/python" -c "
from PIL import Image
open('$R/icon.rgba','wb').write(Image.open('$ROOT/recompose/titles/catinthehat/icon/256.png').convert('RGBA').tobytes())"
"$ROOT/tools/sign-release.sh" "$APP" "$ID" | tail -1
image() {
    rm -f "$DMG"
    "$ROOT/.venv/bin/dmgbuild" -s "$ROOT/tools/dmg-settings.py" -D app="$APP" \
        -D background="$ROOT/release/art/dmg-bg.tiff" "Cat in the Hat Mac Port" "$DMG" >/dev/null
    codesign --force --timestamp --sign "$ID" "$DMG"
    # Say why when Apple's notary refuses or cannot be reached (a missing
    # cat-notary profile used to end the script here with no message).
    local out
    out="$(xcrun notarytool submit "$DMG" --keychain-profile cat-notary --wait 2>&1 | tr '\r' '\n')" || true
    if ! grep -qE "^ *status: Accepted" <<<"$out"; then
        echo "NOT NOTARISED: $DMG" >&2
        tail -5 <<<"$out" >&2
        echo "(a missing profile is made with: xcrun notarytool store-credentials cat-notary)" >&2
        exit 1
    fi
    grep -E "^ *status:" <<<"$out" | tail -1
    xcrun stapler staple "$DMG" | tail -1
}
image
xcrun stapler staple "$APP" | tail -1
image
spctl -a -vv -t open --context context:primary-signature "$DMG" 2>&1 | head -2
spctl -a -vv "$APP" 2>&1 | head -2
ls -la "$DMG"
