#!/usr/bin/env python3
"""Upscale all decoded R24 images (hd-pack/r24-orig) to hd-pack/r24-4x, 4x.

Identical images (19 archives carry the same LOADSCR.R24) are upscaled once and
copied.  Full-screen images are not tileable, so wrap is off.

Usage: r24_pack.py PROJECT_ROOT MODEL [--duty 0.75]
"""
import argparse
import hashlib
import os
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from upscale import Upscaler, process  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("root")
    ap.add_argument("model")
    ap.add_argument("--duty", type=float, default=0.75)
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args()
    src_root = os.path.join(a.root, "hd-pack", "r24-orig")
    dst_root = os.path.join(a.root, "hd-pack", "r24-4x")
    groups = {}
    for arch in sorted(os.listdir(src_root)):
        d = os.path.join(src_root, arch)
        if not os.path.isdir(d):
            continue
        for f in sorted(os.listdir(d)):
            if f.endswith(".png"):
                p = os.path.join(d, f)
                h = hashlib.sha256(open(p, "rb").read()).hexdigest()
                groups.setdefault(h, []).append(os.path.join(arch, f))
    print(f"{sum(len(v) for v in groups.values())} images, {len(groups)} unique", flush=True)
    up = None
    t0 = time.perf_counter()
    for n, (h, rels) in enumerate(sorted(groups.items(), key=lambda kv: kv[1][0]), 1):
        first = os.path.join(dst_root, rels[0])
        if a.force or not os.path.exists(first):
            if up is None:
                up = Upscaler(a.model)
                print(f"model {a.model} ({up.arch}) on {up.device}", flush=True)
            b0 = up.busy
            process(up, os.path.join(src_root, rels[0]), first, wrap="off", duty=a.duty)
            print(f"[{n}/{len(groups)}] {rels[0]} ({up.busy - b0:.1f}s)", flush=True)
        for r in rels[1:]:
            dst = os.path.join(dst_root, r)
            if a.force or not os.path.exists(dst):
                os.makedirs(os.path.dirname(dst), exist_ok=True)
                shutil.copyfile(first, dst)
    with open(os.path.join(dst_root, "MODEL.txt"), "w") as f:
        f.write(f"model: {a.model}\nscale: 4\nsource: hd-pack/r24-orig (decoded by tools/upscale/extract_r24.py, upright RGB)\n")
    print(f"done in {time.perf_counter() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
