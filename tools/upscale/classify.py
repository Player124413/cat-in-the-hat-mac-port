#!/usr/bin/env python3
"""Classify dumped textures into upscaling classes from measurable features.

Reads <dump_dir>/*.png (and files.csv / index.csv next to them when present) and
writes a CSV: key,class,format,w,h,alpha,tileable,std,name,source

Classes (first match wins):
  fullscreen   640x480/640x512 pictures (R24 loading screens, gallery)
  font-ui      names starting HUD/BMPFONT/SELECT/XBOX/SYSTEM/GLOBAL/MU, or 256x1024 atlases
  particle     R8G8B8A8 with soft (non-binary) alpha, or names with PART/STAR/MAGIC
  tiny         either side <= 32 px
  flat         near-uniform colour (per-channel std < 6): nothing for a model to add
  cutout       palettised with near-binary alpha (foliage, fences, sprites)
  world-tile   opaque and tileable (wraps)
  atlas        everything else opaque: character skins, props, packed atlases

Usage: classify.py DUMP_DIR OUT.csv
"""
import csv
import os
import re
import sys

import numpy as np
from PIL import Image

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from upscale import is_cutout, is_tileable, load_png  # noqa: E402

FMT = {"0b": "P8", "3c": "R8G8B8A8", "3b": "B8G8R8A8", "1e": "LIN_X8R8G8B8"}
UI = re.compile(r"^(HUD|NHUD|BMPFON|SELECT|XBOX|SYSTEM|GLOBAL|MU|SHOTVA|NMARKD|NCAPTU)", re.I)
PART = re.compile(r"(PART|STAR|MAGIC|SPARK|SMOKE|GLOW|BUB)", re.I)


def meta(d):
    names = {}
    p = os.path.join(d, "files.csv")
    if os.path.exists(p):
        for r in csv.DictReader(open(p)):
            names.setdefault(r["key"], (r.get("name") or "", r.get("source") or ""))
    return names


def classify(key, path, names):
    fmt = FMT.get(key[:2], key[:2])
    w, h = (int(v) for v in key.split("_")[1].split("x"))
    rgb, alpha = load_png(path)
    name, src = names.get(key, ("", ""))
    std = float(rgb.reshape(-1, 3).astype(np.float32).std(axis=0).max())
    if alpha is None:
        akind = "none"
    elif is_cutout(alpha):
        akind = "cutout"
    else:
        akind = "soft"
    tile = akind != "cutout" and is_tileable(rgb)
    if (w, h) in ((640, 480), (640, 512)):
        c = "fullscreen"
    elif UI.match(name) or (w, h) == (256, 1024):
        c = "font-ui"
    elif (fmt != "P8" and akind == "soft") or PART.search(name):
        c = "particle"
    elif min(w, h) <= 32:
        c = "tiny"
    elif std < 6:
        c = "flat"
    elif akind != "none":
        c = "cutout"
    elif tile:
        c = "world-tile"
    else:
        c = "atlas"
    return dict(key=key, cls=c, format=fmt, w=w, h=h, alpha=akind, tileable=int(tile),
                std=round(std, 1), name=name, source=os.path.basename(src.split(":")[0]) if src else "")


def main(d, out):
    names = meta(d)
    keys = sorted(f[:-4] for f in os.listdir(d) if f.endswith(".png"))
    rows = [classify(k, os.path.join(d, k + ".png"), names) for k in keys]
    with open(out, "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        wr.writeheader()
        wr.writerows(rows)
    from collections import Counter
    print(Counter(r["cls"] for r in rows).most_common())


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
