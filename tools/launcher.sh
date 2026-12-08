#!/bin/bash
# Open the new launcher in a window, set up as tools/play.sh sets up the game:
# the Vulkan SDK (env.sh), the game in play/game, saves in play/saves,
# settings in play/user (the same ones play.sh plays with), the keyboard
# bindings in config/input_bindings.json, and the HD textures and movies.
# Play in the launcher starts the game with all of that; the launcher closes
# while the game runs. Output, the game's included, goes to play/last-run.log.
#
#   tools/launcher.sh                  the launcher as a player sees it
#   LAUNCHER_FRESH=1 tools/launcher.sh with throwaway settings and saves
set -euo pipefail
ROOT="$HOME/cat-in-the-hat-port"
source "$ROOT/env.sh" >/dev/null
P="$ROOT/play"
mkdir -p "$P/saves" "$P/user"
[ -d "$P/game" ] || cp -c -R "$ROOT/recompose/games/CatInTheHat" "$P/game"
BIN="$ROOT/recompose/titles/catinthehat/build/Release"
[ -d "$BIN/art" ] || cp -R "$ROOT/docs/design-refs/launcher-v1/assets" "$BIN/art"
SAVES="$P/saves" USERD="$P/user"
if [ "${LAUNCHER_FRESH:-0}" = 1 ]; then
    T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
    SAVES="$T/saves" USERD="$T/user"; mkdir -p "$SAVES" "$USERD"
fi
HD=()
[ "${PLAY_HD:-1}" = 0 ] || [ ! -d "$ROOT/hd-pack/packs" ] || HD=(RECOMP_TEX_PACK="$ROOT/hd-pack/packs")
MOV=()
[ "${PLAY_HD_MOVIES:-1}" = 0 ] || [ ! -d "$ROOT/hd-movies/FMV" ] || MOV=(RECOMP_MODS="$ROOT/hd-movies")
cd "$BIN"
env RECOMP_GAME_DIR="$P/game" RECOMP_SAVE_DIR="$SAVES" RECOMP_USER_DIR="$USERD" \
    RECOMP_INPUT_CONFIG="$ROOT/config/input_bindings.json" \
    RECOMP_AUDIO="${RECOMP_AUDIO:-apu}" \
    ${HD[@]+"${HD[@]}"} \
    ${MOV[@]+"${MOV[@]}"} \
    "$BIN/catinthehat_recomp_launcher" "$@" 2> "${LAUNCHER_LOG:-$P/last-run.log}"
