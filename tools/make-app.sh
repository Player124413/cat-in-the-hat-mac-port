#!/bin/bash
# Make app/The Cat in the Hat.app: the port as a Mac app you can double-click,
# put in the Dock or open from Launchpad. It plays exactly as tools/play.sh
# does: the same play/ folder (game copy, saves, settings), the same HD
# textures and movies, the same log and sound recording.
#
# FOR THIS MAC ONLY. The app holds the recompiled game code, so it never goes
# to GitHub, a release or anyone else; app/ is in .gitignore. The icon is the
# game's own art, so it lives in app/ too (app/AppIcon-1024.png).
#
# This script never starts the game. It copies the build into a bundle
# (recompose/scripts/make_macos_app.py), adds a launcher and the icon, and
# signs the result for this Mac. Run it again after each rebuild of the game.
set -euo pipefail
ROOT="$HOME/cat-in-the-hat-port"
source "$ROOT/env.sh" >/dev/null
NAME="The Cat in the Hat"
OUT="$ROOT/app"
APP="$OUT/$NAME.app"
EXE="$ROOT/recompose/titles/catinthehat/build/Release/catinthehat_recomp"
ICON_SRC="$OUT/AppIcon-1024.png"
[ -x "$EXE" ] || { echo "no game build at $EXE: build it first" >&2; exit 1; }
mkdir -p "$OUT"

# 1. The bundle: the executable, the Vulkan loader, MoltenVK and DXC, and the
#    libraries the executable links. Signed below, once everything is in.
python3 "$ROOT/recompose/scripts/make_macos_app.py" "$EXE" --name "$NAME" \
    --out "$OUT" --bundle-id local.cat-in-the-hat-port.play --version 1.0 --no-sign

C="$APP/Contents"

# 2. The launcher, which macOS starts in place of the executable. It sets up
#    what play.sh sets up, then hands over to the game. A double-click passes
#    no environment, so play.sh's switches (PLAY_HD=0 and the like) are read
#    from play/app-env if it exists, one VAR=value per line.
cat > "$C/MacOS/cat-in-the-hat" <<'EOF'
#!/bin/bash
# Starts the Cat in the Hat port the way tools/play.sh does (made by
# tools/make-app.sh; edit that, not this copy).
set -uo pipefail
ROOT="$HOME/cat-in-the-hat-port"
P="$ROOT/play"
HERE="$(cd "$(dirname "$0")" && pwd)"
EXE="$HERE/catinthehat_recomp"
fail() {
    /usr/bin/osascript -e "display alert \"The Cat in the Hat can't start\" message \"$1\" as critical" >/dev/null 2>&1
    exit 1
}
[ -d "$ROOT" ] || fail "The project folder $ROOT is missing."
mkdir -p "$P/saves" "$P/user" || fail "Can't make $P."
if [ ! -d "$P/game" ]; then
    [ -f "$ROOT/recompose/games/CatInTheHat/default.xbe" ] || fail "No game files in $ROOT/recompose/games/CatInTheHat."
    /bin/cp -c -R "$ROOT/recompose/games/CatInTheHat" "$P/game" || fail "Can't copy the game folder into $P."
fi
# Optional switches (PLAY_HD=0 and the like), since a double-click passes none.
if [ -f "$P/app-env" ]; then
    while IFS='=' read -r k v; do
        case "$k" in ''|\#*) continue ;; esac
        [[ "$k" =~ ^[A-Z_][A-Z0-9_]*$ ]] && export "$k=$v"
    done < "$P/app-env"
fi
# The bundle carries its own Vulkan loader, MoltenVK and DXC; a terminal that
# sourced env.sh would point at the SDK's instead.
unset VK_DRIVER_FILES VK_ICD_FILENAMES DYLD_LIBRARY_PATH
REC=(); [ "${PLAY_RECORD:-1}" = 0 ] || REC=(RECOMP_AUDIO_CAPTURE="$P/last-run-audio.wav")
HD=();  [ "${PLAY_HD:-1}" = 0 ] || [ ! -d "$ROOT/hd-pack/packs" ] || HD=(RECOMP_TEX_PACK="$ROOT/hd-pack/packs")
MOV=(); [ "${PLAY_HD_MOVIES:-1}" = 0 ] || [ ! -d "$ROOT/hd-movies/FMV" ] || MOV=(RECOMP_MODS="$ROOT/hd-movies")
cd "$HERE" || fail "Can't open the app's own folder."
exec env RECOMP_GAME_DIR="$P/game" RECOMP_SAVE_DIR="$P/saves" RECOMP_USER_DIR="$P/user" \
    RECOMP_INPUT_CONFIG="$ROOT/config/input_bindings.json" \
    RECOMP_AUDIO="${RECOMP_AUDIO:-apu}" \
    RECOMP_DS3D_TRACE="${RECOMP_DS3D_TRACE:-1}" \
    ${REC[@]+"${REC[@]}"} ${HD[@]+"${HD[@]}"} ${MOV[@]+"${MOV[@]}"} \
    "$EXE" "$@" 2> "$P/last-run.log"
EOF
chmod 755 "$C/MacOS/cat-in-the-hat"

# 3. The icon: every size macOS asks for, from the 1024 px picture.
if [ -f "$ICON_SRC" ]; then
    SET="$(mktemp -d)/AppIcon.iconset"; mkdir -p "$SET"
    for s in 16 32 128 256 512; do
        sips -z $s $s "$ICON_SRC" --out "$SET/icon_${s}x${s}.png" >/dev/null
        d=$((s * 2)); sips -z $d $d "$ICON_SRC" --out "$SET/icon_${s}x${s}@2x.png" >/dev/null
    done
    iconutil -c icns "$SET" -o "$C/Resources/AppIcon.icns"
    rm -rf "${SET:?}"
    plutil -replace CFBundleIconFile -string AppIcon "$C/Info.plist"
else
    echo "no $ICON_SRC: the app gets the default icon" >&2
fi

# 4. Point macOS at the launcher, and say it's a game that wants the GPU.
plutil -replace CFBundleExecutable -string cat-in-the-hat "$C/Info.plist"
plutil -replace CFBundleName -string "Cat in the Hat" "$C/Info.plist"   # 15 characters at most
plutil -replace LSApplicationCategoryType -string public.app-category.games "$C/Info.plist"

# 5. Sign for this Mac and check the signature.
codesign --force --deep --sign - "$APP"
codesign --verify --strict --deep "$APP"
touch "$APP"   # so Finder and the Dock pick up the new icon
echo "made $APP"
