#!/bin/bash
# The "before" picture, for showing what the port's upgrades change: the
# game as the Xbox drew it -- 640x480, 4:3, original textures and movies,
# boot logos, 60 fps, no post-processing, original Xbox wording.
# Runs from its own folder (play-original/) with a COPY of play/'s game
# folder and saves, so nothing it does touches play/. Sound runs the same
# way as play.sh (the emulated sound chip); only the pictures differ.
set -euo pipefail
ROOT="$HOME/cat-in-the-hat-port"
source "$ROOT/env.sh" >/dev/null
P="$ROOT/play-original"
mkdir -p "$P/saves" "$P/user/titles"
if [ ! -d "$P/game" ]; then
    if [ -d "$ROOT/play/game" ]; then cp -c -R "$ROOT/play/game" "$P/game"
    else cp -c -R "$ROOT/recompose/games/CatInTheHat" "$P/game"; fi
fi
[ -f "$P/user/titles/56550028.conf" ] || cat > "$P/user/titles/56550028.conf" <<'EOF'
# The original look: every upgrade off (written by tools/play-original.sh).
resolution_scale = 1
widescreen = 0
frame_interp = 1
fps_overlay = 1
pause_in_background = 1
EOF
EXE="$ROOT/recompose/titles/catinthehat/build/Release/catinthehat_recomp"
cd "$(dirname "$EXE")"
exec env RECOMP_GAME_DIR="$P/game" RECOMP_SAVE_DIR="$P/saves" RECOMP_USER_DIR="$P/user" \
    RECOMP_INPUT_CONFIG="$ROOT/config/input_bindings.json" \
    RECOMP_AUDIO="${RECOMP_AUDIO:-apu}" \
    CITH_XBOX_TEXT=1 \
    "$EXE" "$@" 2> "$P/last-run.log"
