#!/usr/bin/env python3
"""Build a texture pack from a dump folder: one upscaled <key>.png per dumped key.

The class of each key comes from classify.py's CSV; the class decides the method:
a model at 4x, Lanczos at 2x, or skip (no replacement; the game keeps its
original).  Images are upscaled exactly as dumped: no flipping, the file name
(the content key) is kept, so the loader matches it.

Usage:
  make_pack.py DUMP_DIR CLASS_CSV OUT_DIR [--plan cls=method:scale ...] [--duty 0.75]
  method is a model id (see upscale.py --list), "lanczos" or "skip".

Writes OUT_DIR/<key>.png and OUT_DIR/PACK.csv (key,class,method,scale,in_w,in_h,
gpu_bytes) plus a summary of the GPU memory the pack costs (RGBA8 + mips).
Re-running skips keys whose PNG already exists (--force redoes them).
"""
import argparse
import csv
import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from upscale import Upscaler, lanczos, process  # noqa: E402

DEFAULT_PLAN = {
    "fullscreen": ("ultrasharp-v2", 4),
    "world-tile": ("pbrify-v4", 4),
    "atlas": ("pbrify-v4", 4),
    "cutout": ("pbrify-v4", 4),
    "font-ui": ("pbrify-rplksrd-v3", 4),
    "tiny": ("pbrify-rplksrd-v3", 4),
    "particle": ("skip", 1),
    "flat": ("skip", 1),
}


class LanczosUp:
    """Stand-in for Upscaler so process() can do Lanczos with the same alpha path."""

    class _Dev:
        type = "cpu"

    def __init__(self, scale):
        self.scale = scale
        self.device = self._Dev()
        self.busy = 0.0

    def upscale_rgb(self, rgb, wrap=False, duty=1.0):
        p = 4
        ap = np.pad(rgb, ((p, p), (p, p), (0, 0)), mode="wrap" if wrap else "edge")
        s = self.scale
        return lanczos(ap, s)[p * s : -p * s, p * s : -p * s]

    def upscale_grey(self, a, wrap=False, duty=1.0):
        return self.upscale_rgb(np.repeat(a[:, :, None], 3, 2), wrap)[:, :, 0]


def gpu_bytes(w, h):
    return int(w * h * 4 * 4 / 3)  # RGBA8 with a full mip chain


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("dump_dir")
    ap.add_argument("class_csv")
    ap.add_argument("out_dir")
    ap.add_argument("--plan", nargs="*", default=[], help="cls=method:scale overrides")
    ap.add_argument("--duty", type=float, default=0.75)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    plan = dict(DEFAULT_PLAN)
    for p in a.plan:
        c, ms = p.split("=")
        m, s = ms.split(":")
        plan[c] = (m, int(s))
    rows = list(csv.DictReader(open(a.class_csv)))
    os.makedirs(a.out_dir, exist_ok=True)
    jobs = {}
    manifest = []
    for r in rows:
        m, s = plan.get(r["cls"], ("skip", 1))
        w, h = int(r["w"]), int(r["h"])
        manifest.append(dict(key=r["key"], cls=r["cls"], method=m, scale=s, in_w=w, in_h=h,
                             gpu_bytes=gpu_bytes(w * s, h * s) if m != "skip" else 0))
        if m != "skip":
            jobs.setdefault((m, s), []).append(r["key"])
    t0 = time.perf_counter()
    for (m, s), keys in sorted(jobs.items()):
        up = LanczosUp(s) if m == "lanczos" else None
        for n, k in enumerate(keys, 1):
            dst = os.path.join(a.out_dir, k + ".png")
            if os.path.exists(dst) and not a.force:
                continue
            if up is None:
                up = Upscaler(m)
                if up.scale != s:
                    sys.exit(f"{m} is {up.scale}x, plan asks {s}x")
                print(f"model {m} ({up.arch}) on {up.device}", flush=True)
            b0 = time.perf_counter()
            process(up, os.path.join(a.dump_dir, k + ".png"), dst, wrap="auto", alpha_mode="auto", duty=a.duty)
            print(f"[{m} {n}/{len(keys)}] {k} ({time.perf_counter() - b0:.1f}s)", flush=True)
        del up
    with open(os.path.join(a.out_dir, "PACK.csv"), "w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=list(manifest[0].keys()))
        wr.writeheader()
        wr.writerows(manifest)
    tot = sum(x["gpu_bytes"] for x in manifest)
    orig = sum(gpu_bytes(x["in_w"], x["in_h"]) for x in manifest)
    by = {}
    for x in manifest:
        k = f'{x["cls"]}->{x["method"]}:{x["scale"]}x'
        c, b = by.get(k, (0, 0))
        by[k] = (c + 1, b + x["gpu_bytes"])
    for k, (c, b) in sorted(by.items()):
        print(f"  {k:40s} {c:4d} keys {b / 2**20:8.1f} MiB")
    print(f"pack GPU size {tot / 2**20:.1f} MiB (originals as RGBA8 {orig / 2**20:.1f} MiB); "
          f"{time.perf_counter() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
