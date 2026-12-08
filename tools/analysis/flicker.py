#!/usr/bin/env python3
"""Find one-frame flicker in a folder of consecutive present dumps
(RECOMP_PRESENT_DUMP + RECOMP_PRESENT_DUMP_TICKS=a-b, _FRAMES=2 for in-betweens).
In presents a, b, c it counts pixels where b differs from both a and c by more
than T while a and c agree within T/3, and reports in-between frames (names
ending in "i") apart from the title's own frames.
Usage: tools/upscale/.venv/bin/python -I flicker.py <dir> [T=60]"""
import glob, os, re, statistics, sys
import numpy as np
from PIL import Image

d = sys.argv[1]; T = int(sys.argv[2]) if len(sys.argv) > 2 else 60
fs = sorted(glob.glob(os.path.join(d, "*.png")),
            key=lambda p: [int(x) for x in re.findall(r"\d+", os.path.basename(p))])
res, win = [], []
for f in fs:
    win = (win + [(f, np.asarray(Image.open(f).convert("RGB")).astype(np.int16))])[-3:]
    if len(win) < 3: continue
    (_, a), (fb, b), (_, c) = win
    if not (a.shape == b.shape == c.shape): continue
    m = (np.abs(b - a).max(2) > T) & (np.abs(b - c).max(2) > T) & (np.abs(c - a).max(2) < T // 3)
    if m.any():
        ys, xs = np.nonzero(m)
        res.append((int(m.sum()), os.path.basename(fb), (xs.min(), ys.min(), xs.max(), ys.max())))
for name, sel in (("in-betweens", lambda n: n.endswith("i.png")), ("title frames", lambda n: not n.endswith("i.png"))):
    v = [n for n, f, _ in res if sel(f)]
    print("%s with flicker pixels: %d, median %s, max %s" % (name, len(v), statistics.median(v) if v else 0, max(v) if v else 0))
for n, f, bb in sorted(res, reverse=True)[:15]:
    print(n, f, "box", tuple(int(x) for x in bb))
