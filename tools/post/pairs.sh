#!/bin/bash
# pairs.sh <name> <off tag> <on tag> <shot> [<shot> ...]
# Before/after pairs of live run screenshots (tools/run.sh tags) into
# hd-pack/compare/post/<name>/: <shot>_off.png, <shot>_on.png, and a contact
# sheet (sheet.png: one row per shot, off left, on right). The runs follow
# the same input script, so shot N is the same moment within a frame or two,
# not the identical frame.
set -euo pipefail
ROOT="$HOME/cat-in-the-hat-port"
P=$ROOT/recompose/games/_pipeline/catinthehat
FF=/opt/homebrew/bin/ffmpeg
NAME=${1:?name}; OFF=${2:?off tag}; ON=${3:?on tag}; shift 3
D=$ROOT/hd-pack/compare/post/$NAME
mkdir -p "$D"
ins=(); fl=""; n=0
for s in "$@"; do
  cp "$P/$OFF/shots/f$s.png" "$D/f${s}_off.png"
  cp "$P/$ON/shots/f$s.png" "$D/f${s}_on.png"
  ins+=(-i "$D/f${s}_off.png" -i "$D/f${s}_on.png")
  fl="$fl[$((2*n))]scale=-2:480[o$n];[$((2*n+1))]scale=-2:480[e$n];[o$n][e$n]hstack[r$n];"
  n=$((n+1))
done
rows=""; for ((i=0;i<n;i++)); do rows="$rows[r$i]"; done
if [ $n -gt 1 ]; then fl="$fl${rows}vstack=inputs=$n"; else fl="${fl%;}"; fl="${fl%\[r0\]}"; fi
"$FF" -loglevel error -y "${ins[@]}" -filter_complex "$fl" "$D/sheet.png"
echo "$D/sheet.png"
