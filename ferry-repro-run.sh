#!/bin/zsh
# Usage: run.sh VARIANT   — resets sandbox data from the backup, applies the variant, runs headless.
set -eu
SP=${0:A:h}
T=$SP/sandbox
B=~/Games/pokemon-love2d-backup-20261124-143848/pokemon-love2d
V=$1
rsync -a --delete $B/saves/ $T/saves/
cp $B/options.lua $T/options.lua
cp $B/options.lua.bak $T/options.lua.bak
rm -f $T/$V-*.png(N)
python3 -I - "$T/options.lua" "$V" <<'PY'
import sys, re
p, v = sys.argv[1], sys.argv[2]
s = open(p).read()
def mo(body):
    global s
    assert '  modOptions = ' not in s
    s = s.replace('  modOrder = {', '  modOptions = {\n    frlg_qol_instant_text = { %s },\n  },\n  modOrder = {' % body, 1)
if v == 'fast': mo('mode = "fast"')
elif v == 'textoff': mo('enabled = false')
elif v == 'centered': s = s.replace('uiLayout = "dynamic"', 'uiLayout = "centered"', 1)
elif v == 'tilt': s = s.replace('  tilt = 0,', '  tilt = 2,', 1)
elif v == 'buttonmode': s = s.replace('    buttonMode = 0,', '    buttonMode = 2,', 1)
elif v == 'dualscreen':
    s = re.sub(r'(firered = \{\n(?:      .*\n)*?      )frlg_dual_screen = false', r'\1frlg_dual_screen = true', s, count=1)
open(p, 'w').write(s)
PY
env V=$V POKEPORT_IDENTITY=pokemon-ferry-claude-sandbox POKEPORT_BACKGROUND=1 POKEPORT_VERSION=firered \
  POKEPORT_DRIVER=$SP/driver.lua $T/gen1recomp.app/Contents/MacOS/love --speed 6 > $SP/log-$V.txt 2>&1 || echo "exit=$?"
grep -E '^(ROOT|LOADED|AT|MSG|OPEN|CONFIRM|AUTOPICK|RESULT|CURSOR|ARRIVAL|SAVED|VERDICT|LUA ERROR)|driver error' $SP/log-$V.txt | cut -c1-230
