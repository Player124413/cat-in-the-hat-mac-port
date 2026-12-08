#!/usr/bin/env python3
"""Contact sheets comparing upscaler results on the same crop.

For each input image it writes one PNG sheet per crop with labelled panels:
  overview (whole image, crop marked) | original, nearest-neighbour 4x |
  Lanczos 4x | one panel per model (read from RUNS/<model>/<relpath>).
Panels show the crop at 1:1 of the 4x result, so a 80 px input crop is a 320 px
panel.  Alpha images are composited over a grey checkerboard so fringes show.
Tileable inputs (same test as upscale.py) are cropped across the wrap corner, so a
seam would be visible in the middle of the panel.

Usage:
  sheet.py --inputs hd-pack/bakeoff/inputs --runs hd-pack/bakeoff/out \
           --out hd-pack/bakeoff/sheets [--models a,b,c] [--crop 80] [--crops 1]
           [--only r24/photo-face.png ...] [--at r24/photo-face.png=200,120]
"""
import argparse
import os
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from upscale import is_tileable, list_models  # noqa: E402

S = 4
LABEL_H = 18


def font():
    for f in ("/System/Library/Fonts/Supplemental/Arial.ttf", "/System/Library/Fonts/Helvetica.ttc"):
        if os.path.exists(f):
            try:
                return ImageFont.truetype(f, 13)
            except OSError:
                pass
    return ImageFont.load_default()


def checker(h, w, n=16):
    y, x = np.mgrid[0:h, 0:w]
    c = (((y // n) + (x // n)) % 2).astype(np.float32)
    v = 150 + 50 * c
    return np.dstack([v, v, v])


def flatten(im):
    """PIL image -> uint8 RGBA array (alpha 255 when the image has none)."""
    return np.asarray(im.convert("RGBA"))


def over_checker(a):
    """RGBA panel -> RGB composited over a checkerboard drawn at panel scale."""
    a = a.astype(np.float32)
    bg = checker(a.shape[0], a.shape[1])
    al = a[..., 3:4] / 255.0
    return np.clip(a[..., :3] * al + bg * (1 - al), 0, 255).astype(np.uint8)


def best_crops(rgb, c, n):
    """Top-n non-overlapping c x c windows by gradient energy (deterministic)."""
    g = rgb.astype(np.float32).mean(axis=2)
    e = np.zeros_like(g)
    e[:, 1:] += np.abs(np.diff(g, axis=1))
    e[1:, :] += np.abs(np.diff(g, axis=0))
    h, w = g.shape
    c = min(c, h, w)
    ii = np.pad(e, ((1, 0), (1, 0))).cumsum(0).cumsum(1)
    box = ii[c:, c:] - ii[:-c, c:] - ii[c:, :-c] + ii[:-c, :-c]
    picks = []
    box = box.copy()
    for _ in range(n):
        y, x = np.unravel_index(np.argmax(box), box.shape)
        picks.append((int(x), int(y)))
        box[max(0, y - c) : y + c, max(0, x - c) : x + c] = -1
    return picks, c


def wrap_crop(arr, x, y, c, s=1):
    h, w = arr.shape[:2]
    ys = np.arange(y * s, (y + c) * s) % h
    xs = np.arange(x * s, (x + c) * s) % w
    return arr[np.ix_(ys, xs)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--runs", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--models", default="")
    ap.add_argument("--crop", type=int, default=80)
    ap.add_argument("--crops", type=int, default=1)
    ap.add_argument("--cols", type=int, default=4)
    ap.add_argument("--only", nargs="*", default=[])
    ap.add_argument("--at", nargs="*", default=[], help="relpath=x,y manual crop origin")
    a = ap.parse_args()
    models = [m for m in a.models.split(",") if m] or [m for m in list_models() if os.path.isdir(os.path.join(a.runs, m))]
    manual = {}
    for spec in a.at:
        k, v = spec.split("=")
        manual.setdefault(k, []).append(tuple(int(t) for t in v.split(",")))
    fnt = font()
    rels = []
    for root, _, files in os.walk(a.inputs):
        for f in sorted(files):
            if f.lower().endswith(".png"):
                rels.append(os.path.relpath(os.path.join(root, f), a.inputs))
    rels.sort()
    if a.only:
        rels = [r for r in rels if r in a.only]
    os.makedirs(a.out, exist_ok=True)
    for rel in rels:
        src = Image.open(os.path.join(a.inputs, rel))
        src.load()
        orig = flatten(src)
        tile = max(src.size) <= 512 and is_tileable(np.asarray(src.convert("RGB")))
        if rel in manual:
            crops, c = manual[rel], a.crop
        elif tile:
            crops, c = best_crops(orig[..., :3], a.crop, a.crops)
            crops = [(orig.shape[1] - c // 2, orig.shape[0] - c // 2)] + crops
        else:
            crops, c = best_crops(orig[..., :3], a.crop, a.crops)
        lanc = flatten(src.resize((src.width * S, src.height * S), Image.LANCZOS))
        results = []
        for m in models:
            p = os.path.join(a.runs, m, rel)
            results.append((m, flatten(Image.open(p)) if os.path.exists(p) else None))
        P = c * S
        for k, (cx, cy) in enumerate(crops):
            panels = []
            # overview
            ov = Image.fromarray(over_checker(orig))
            ov.thumbnail((P, P))
            sc = ov.width / orig.shape[1]
            canvas = Image.new("RGB", (P, P), (40, 40, 40))
            canvas.paste(ov, ((P - ov.width) // 2, (P - ov.height) // 2))
            d = ImageDraw.Draw(canvas)
            ox, oy = (P - ov.width) // 2, (P - ov.height) // 2
            d.rectangle([ox + cx * sc, oy + cy * sc, ox + (cx + c) * sc, oy + (cy + c) * sc], outline=(255, 0, 0), width=2)
            seam = tile and k == 0
            panels.append(("overview" + (" (tileable: wrap seam at centre)" if seam else ""), np.asarray(canvas)))
            near = np.repeat(np.repeat(wrap_crop(orig, cx, cy, c), S, 0), S, 1)
            panels.append((f"original {src.width}x{src.height} (nearest)", near))
            panels.append(("Lanczos 4x", wrap_crop(lanc, cx, cy, c, S)))
            for m, r in results:
                panels.append((m, wrap_crop(r, cx, cy, c, S) if r is not None else np.full((P, P, 4), 60, np.uint8)))
            cols = a.cols
            rows = (len(panels) + cols - 1) // cols
            sheet = Image.new("RGB", (cols * P, rows * (P + LABEL_H)), (255, 255, 255))
            d = ImageDraw.Draw(sheet)
            for i, (lab, arr) in enumerate(panels):
                x, y = (i % cols) * P, (i // cols) * (P + LABEL_H)
                if arr.shape[2] == 4:
                    arr = over_checker(arr)
                sheet.paste(Image.fromarray(np.ascontiguousarray(arr)), (x, y + LABEL_H))
                d.text((x + 3, y + 2), lab, fill=(0, 0, 0), font=fnt)
            name = rel.replace("/", "__")[:-4] + (f"__crop{k}" if len(crops) > 1 else "") + ".png"
            sheet.save(os.path.join(a.out, name))
            print(os.path.join(a.out, name))


if __name__ == "__main__":
    main()
