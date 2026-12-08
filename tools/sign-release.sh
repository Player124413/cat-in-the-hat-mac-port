#!/bin/bash
# Sign the self-building release app for download: every Mach-O file inside
# it, inside out, with the Developer ID, the hardened runtime and a secure
# timestamp, then the bundle. It contains no game code (the release never
# does). Notarising is a separate step (xcrun notarytool), which needs a
# credential stored in the Keychain by the account holder.
#   tools/sign-release.sh [app] [identity]
set -euo pipefail
ROOT="$HOME/cat-in-the-hat-port"
APP="${1:-$ROOT/release/catinthehat/The Cat in the Hat.app}"
ID="${2:-Developer ID Application: Johnathon Debrey (7GUWP686TF)}"
ENT="$ROOT/tools/release-entitlements.plist"
[ -d "$APP" ] || { echo "no app at $APP" >&2; exit 1; }
LIST="$(mktemp)"
# Mach-O files: by magic, not by name (zig, cmake, python, .so, .dylib).
find "$APP/Contents" -type f ! -path "*/_CodeSignature/*" -print0 |
  while IFS= read -r -d '' f; do
    m=$(head -c 4 "$f" | xxd -p 2>/dev/null || true)
    case "$m" in cffaedfe|cefaedfe|cafebabe|feedfacf|feedface) printf '%s\0' "$f" ;; esac
  done > "$LIST"
n=$(tr -cd '\0' < "$LIST" | wc -c | tr -d ' ')
echo "signing $n Mach-O files"
# Deepest paths first, the launcher (Contents/MacOS) last.
tr '\0' '\n' < "$LIST" | awk '{ print gsub("/","/") "\t" $0 }' | sort -rn | cut -f2- |
  while IFS= read -r f; do
    codesign --force --timestamp --options runtime --entitlements "$ENT" --sign "$ID" "$f" 2>/dev/null ||
      { echo "FAILED: $f" >&2; exit 1; }
  done
codesign --force --timestamp --options runtime --entitlements "$ENT" --sign "$ID" "$APP"
codesign --verify --deep --strict "$APP" && echo "signed and verified: $APP"
rm -f "$LIST"
