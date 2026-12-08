#!/bin/bash
# run.sh for the texture-pack work tree (recompose-tex). Run the recompiled title once, on a fresh clone of the game folder with
# fresh save and user dirs, muted and in the background.
#   tools/run.sh <tag> <seconds> "<RECOMP_INPUT_SEQ>" [shot_every_ms] [extra env...]
set -euo pipefail
ROOT="$HOME/cat-in-the-hat-port"
source "$ROOT/env.sh" >/dev/null
P="$ROOT/recompose-tex/games/_pipeline/catinthehat"
TAG="${1:?tag}"; SECS="${2:?seconds}"; SEQ="${3:-}"; EVERY="${4:-2000}"
shift 4 2>/dev/null || shift $#
R="$P/$TAG"
[ -e "$R" ] && { echo "$R exists" >&2; exit 1; }
mkdir -p "$R/saves" "$R/user" "$R/shots"
cp -c -R "$ROOT/recompose-tex/games/CatInTheHat" "$R/game"
EXE="$ROOT/recompose-tex/titles/catinthehat/build/Release/catinthehat_recomp"
BASE=$(ls "$P"/runs/*.err 2>/dev/null | sort | tail -1 || true)
# RECOMP_AUDIO=apu as in tools/play.sh, so a test hears what a player does;
# pass RECOMP_AUDIO=native as an extra to test the replacement path.
env RECOMP_MUTE=1 RECOMP_WINDOW_BACKGROUND=1 RECOMP_AUDIO=apu \
    RECOMP_GAME_DIR="$R/game" RECOMP_SAVE_DIR="$R/saves" RECOMP_USER_DIR="$R/user" \
    RECOMP_INPUT_SEQ="$SEQ" \
    RECOMP_PRESENT_DUMP="$R/shots/f" RECOMP_PRESENT_DUMP_EVERY_MS="$EVERY" RECOMP_PRESENT_DUMP_MAX=400 \
    "$@" \
    python3 "$ROOT/recompose-tex/scripts/run_and_report.py" "$EXE" --seconds "$SECS" \
      --out-dir "$P/runs" --tag "$TAG" ${BASE:+--baseline "$BASE"} || true
# Keep screenshots as lossless PNG; the BMPs are ~5x larger.
if ls "${R:?}"/shots/*.bmp >/dev/null 2>&1; then
    sips -s format png "${R:?}"/shots/*.bmp --out "${R:?}/shots" >/dev/null 2>&1 &&
        rm -f "${R:?}"/shots/*.bmp
fi
