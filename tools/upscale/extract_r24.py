#!/usr/bin/env python3
"""Extract the game's .R24 full-screen images from its WAD/INF archives to PNG.

Archive layout (data/<dir>/<name>.wad + .inf): the .inf is a table of 24-byte
records {u32 offset in 2048-byte sectors, u32 size in bytes, char name[16]}.

R24 layout (determined from the files):
  0x00 u32  0x00001300   format tag
  0x04 u32  0x00000080   header size (pixels start here)
  0x08 u16  width        640
  0x0A u16  height       512 (480 for XBOX_LEGAL)
  0x0C ...  zero padding up to 0x80
  0x80      width*height pixels, 4 bytes each, stored B,G,R,A (A always 0xFF),
            rows stored BOTTOM to top (flipped vertically on decode).

Usage: extract_r24.py GAME_DIR OUT_DIR
Writes OUT_DIR/<archive>/<NAME>.png  (archive = INF basename, e.g. Hub).
"""
import glob
import os
import struct
import sys

import numpy as np
from PIL import Image


def entries(inf):
    d = open(inf, "rb").read()
    for i in range(len(d) // 24):
        off, size, name = struct.unpack_from("<II16s", d, i * 24)
        yield name.split(b"\0")[0].decode("latin1"), off * 2048, size


def decode(b):
    tag, hdr, w, h = struct.unpack_from("<IIHH", b, 0)
    if tag != 0x1300 or hdr != 0x80 or len(b) != hdr + w * h * 4:
        raise ValueError(f"unexpected R24 header tag={tag:#x} hdr={hdr} {w}x{h} len={len(b)}")
    px = np.frombuffer(b, np.uint8, w * h * 4, hdr).reshape(h, w, 4)[::-1]
    rgb = px[:, :, [2, 1, 0]]  # BGRA -> RGB
    return Image.fromarray(np.ascontiguousarray(rgb), "RGB"), px[:, :, 3]


def main(game, out):
    n = 0
    for inf in sorted(glob.glob(os.path.join(game, "data", "*", "*.inf"))):
        arch = os.path.splitext(os.path.basename(inf))[0]
        wad = inf[:-4] + ".wad"
        for name, off, size in entries(inf):
            if not name.upper().endswith(".R24"):
                continue
            with open(wad, "rb") as f:
                f.seek(off)
                b = f.read(size)
            img, a = decode(b)
            if a.min() != 255:
                print(f"note: {arch}/{name} has non-opaque alpha (min {a.min()})")
            d = os.path.join(out, arch)
            os.makedirs(d, exist_ok=True)
            img.save(os.path.join(d, os.path.splitext(name)[0] + ".png"), optimize=False)
            n += 1
    print(f"extracted {n} R24 images to {out}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
