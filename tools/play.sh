#!/bin/bash
# Play the recompiled Cat in the Hat with sound, in a window you control.
# Saves persist in play/saves. Keyboard: arrows move, Z = A (jump/select),
# X = B, A = X, S = Y, Enter = START, I/J/K/L = camera. A controller works too.
set -euo pipefail
ROOT="$HOME/cat-in-the-hat-port"
source "$ROOT/env.sh" >/dev/null
P="$ROOT/play"
mkdir -p "$P/saves" "$P/user"
[ -d "$P/game" ] || cp -c -R "$ROOT/recompose/games/CatInTheHat" "$P/game"
EXE="$ROOT/recompose/titles/catinthehat/build/Release/catinthehat_recomp"
cd "$(dirname "$EXE")"
# Sound: the game's own DirectSound drives the emulated Xbox sound chip
# (RECOMP_AUDIO=apu), which mixes 3D sounds the way the console does (HRTF,
# submixes). RECOMP_AUDIO=native picks the faster replacement path, which
# plays this game's 3D sounds about 8 dB too loud (docs/bringup.md).
# The session's sound is also recorded to play/last-run-audio.wav (about
# 23 MB a minute, replaced at each start) so a problem can be found from the
# recording instead of from test runs. PLAY_RECORD=0 turns that off.
REC=()
[ "${PLAY_RECORD:-1}" = 0 ] || REC=(RECOMP_AUDIO_CAPTURE="$P/last-run-audio.wav")
# HD textures: every pack under hd-pack/packs/ is used (AI-upscaled 4x
# replacements, looked up by content; a texture with no replacement is drawn
# as the game has it). PLAY_HD=0 plays with the original textures.
HD=()
[ "${PLAY_HD:-1}" = 0 ] || [ ! -d "$ROOT/hd-pack/packs" ] || HD=(RECOMP_TEX_PACK="$ROOT/hd-pack/packs")
# HD movies: an upscaled file in hd-movies/FMV/<name>.mp4 plays in place of
# the disc's movie of that name (a movie with no file there plays as the
# game has it). PLAY_HD_MOVIES=0 plays the original movies.
MOV=()
[ "${PLAY_HD_MOVIES:-1}" = 0 ] || [ ! -d "$ROOT/hd-movies/FMV" ] || MOV=(RECOMP_MODS="$ROOT/hd-movies")
exec env RECOMP_GAME_DIR="$P/game" RECOMP_SAVE_DIR="$P/saves" RECOMP_USER_DIR="$P/user" \
    RECOMP_INPUT_CONFIG="$ROOT/config/input_bindings.json" \
    RECOMP_AUDIO="${RECOMP_AUDIO:-apu}" \
    RECOMP_DS3D_TRACE="${RECOMP_DS3D_TRACE:-1}" \
    ${REC[@]+"${REC[@]}"} \
    ${HD[@]+"${HD[@]}"} \
    ${MOV[@]+"${MOV[@]}"} \
    "$EXE" "$@" 2> "$P/last-run.log"
