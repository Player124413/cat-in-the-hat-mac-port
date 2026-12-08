#!/bin/bash
# Compile every pass of an HLSL file with the runtime's DXC arguments.
source "$HOME/cat-in-the-hat-port/env.sh" >/dev/null 2>&1
F="${1:?hlsl}"
A="-spirv -O3 -HV 2018 -fvk-use-dx-layout -fvk-b-shift 8 0 -fvk-t-shift 16 0 -fvk-s-shift 32 0"
out=$(mktemp -d)
fail=0
dxc $A -T vs_6_0 -E vs_main -fvk-b-shift 0 0 "$F" -Fo "$out/vs.spv" >/dev/null 2>$out/err || { echo "VS:"; cat $out/err; fail=1; }
for p in PASS_LINEARIZE PASS_GTAO PASS_AO_BLUR PASS_BLOOM_PRE PASS_BLOOM_DOWN PASS_BLOOM_UP $EXTRA; do
  dxc $A -T ps_6_0 -E ps_main -D$p=1 "$F" -Fo "$out/p.spv" >/dev/null 2>$out/err || { echo "$p:"; cat $out/err; fail=1; }
done
for f in $(seq 1 31); do
  D="-DPASS_APPLY=1"
  (( f & 1 )) && D="$D -DUSE_AO=1"; (( f & 2 )) && D="$D -DUSE_BLOOM=1"; (( f & 4 )) && D="$D -DUSE_LUT=1"
  (( f & 8 )) && D="$D -DUSE_GRADE=1"; (( f & 16 )) && D="$D -DUSE_CAS=1"
  dxc $A -T ps_6_0 -E ps_main $D "$F" -Fo "$out/a.spv" >/dev/null 2>$out/err || { echo "apply $f:"; head -20 $out/err; fail=1; }
done
# The debug views (RECOMP_POST_DEBUG): ao and depth with AO, bloom with bloom.
for D in "-DUSE_AO=1 -DUSE_DEBUG=1" "-DUSE_AO=1 -DUSE_DEBUG=3" "-DUSE_BLOOM=1 -DUSE_DEBUG=2" \
         "-DUSE_AO=1 -DUSE_BLOOM=1 -DUSE_CAS=1 -DUSE_DEBUG=3"; do
  dxc $A -T ps_6_0 -E ps_main -DPASS_APPLY=1 $D "$F" -Fo "$out/a.spv" >/dev/null 2>$out/err || { echo "debug $D:"; head -20 $out/err; fail=1; }
done
rm -rf "${out:?}"
echo "fail=$fail"
