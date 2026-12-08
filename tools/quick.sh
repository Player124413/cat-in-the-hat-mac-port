#!/bin/bash
# Quick muted test run that starts in a level (CITH_BOOT_LEVEL), with the
# player's settings on throwaway copies. About 16 s to be in the level.
#   tools/quick.sh <tag> <level> <seconds> "<extra input steps>" [shot_ms] [VAR=value ...]
# Levels: 3 Plant, 6 Clock, 9 Fridge, 12 Gramfone, 15 ChemSet, 18 Bath,
# 21 Engine, 24 Boiler, 27 Washer, 30 Attic, 33-35 Boss1-3, 36 Secret
# (bonus +2; second part +1 only for Fridge, ChemSet, Engine, Boiler, Attic:
# there is no Plant2, Clock2, Gramfone2, Bath2 or Washer2). Input times are ms from the first pad read;
# the level is up at about 16000. To start from a saved game: copy play/saves
# somewhere, pass RECOMP_SAVE_DIR=<copy> CITH_BOOT_LEVEL_FROM_HUB=1 and the steps
# "16500:a,19000:dpad_down,20500:a,23500:a" (Start Game, Load Game, the slot).
set -euo pipefail
ROOT="$HOME/cat-in-the-hat-port"
TAG="${1:?tag}"; LEVEL="${2:?level}"; SECS="${3:?seconds}"; STEPS="${4:-}"; EVERY="${5:-500}"
shift 5 2>/dev/null || shift $#
P="$ROOT/recompose/games/_pipeline/catinthehat"
U="$P/$TAG-user"
rm -rf "${P:?}/$TAG" "${U:?}"
cp -R "$ROOT/play/user" "$U"
SEQ="2000:start,4000:start,6000:start,8000:start,10000:start,12000:start${STEPS:+,$STEPS}"
"$ROOT/tools/run.sh" "$TAG" "$SECS" "$SEQ" "$EVERY" RECOMP_USER_DIR="$U" \
    RECOMP_XMV_SKIP="vug, universal, dreamworks, magenta, intro1, teaser" \
    CITH_BOOT_LEVEL="$LEVEL" RECOMP_TEX_PACK="$ROOT/hd-pack/packs" "$@" >/dev/null 2>&1
ls "$P/$TAG/shots" | wc -l
