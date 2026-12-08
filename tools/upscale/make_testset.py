#!/usr/bin/env python3
"""Build the bake-off input sets under hd-pack/bakeoff/inputs/.

  r24/        8 varied full-screen R24 images (from hd-pack/r24-orig)
  textures/   the loose files in the game's Textures/ folder, decoded
  synthetic/  256x256 crops of game screenshots and art, quantised to a 256-colour
              palette without (_q256) and with Floyd-Steinberg dithering (_q256fs),
              to imitate the game's 8-bit palettised textures; plus one tileable one.

Usage: make_testset.py PROJECT_ROOT
"""
import os
import struct
import sys

import numpy as np
from PIL import Image

R24 = [
    ("Clock/LOADSCR", "loadscreen"),
    ("Global/XBOX_LEGAL", "legal-text"),
    ("Global/UNIVERSAL", "logo-universal"),
    ("Global/DREAM", "logo-dreamworks"),
    ("Hub/GALLERY04", "photo-face"),
    ("Hub/GALLERY07", "photo-cat"),
    ("Hub/GALLERY09", "concept-house"),
    ("Hub/GALLERY33", "concept-cupcake"),
]

SHOTS = "recompose/games/_pipeline/catinthehat"
# (source, crop box in source pixels, name).  Screenshot crops are 512 px of a 2x
# render scaled to 256, so detail density is roughly that of a game texture.
SYN = [
    (f"{SHOTS}/lvl4/shots/f006.png", (0, 100, 512, 612), "wallpaper-stairs"),
    (f"{SHOTS}/lvl4/shots/f012.png", (128, 64, 640, 576), "clock-gears"),
    (f"{SHOTS}/lvl4/shots/f003.png", (380, 0, 892, 512), "cat-character"),
    (f"{SHOTS}/lvl4/shots/f007.png", (300, 448, 812, 960), "dialogue-font"),
    (f"{SHOTS}/lvl4/shots/f005.png", (256, 0, 768, 512), "green-room"),
    (f"{SHOTS}/fix2/shots/f008.png", (400, 100, 912, 612), "title-logo"),
    ("hd-pack/r24-orig/Hub/GALLERY09.png", (100, 40, 356, 296), "concept-paint"),
]


def quant(im, dither):
    pal = im.quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE)
    if not dither:
        return pal.convert("RGB")
    return im.quantize(palette=pal, dither=Image.Dither.FLOYDSTEINBERG).convert("RGB")


def dds_faces(path):
    b = open(path, "rb").read()
    assert b[:4] == b"DDS "
    h, w = struct.unpack_from("<II", b, 12)
    mips = max(1, struct.unpack_from("<I", b, 28)[0])
    fourcc = b[84:88]
    caps2 = struct.unpack_from("<I", b, 112)[0]
    n = {b"DXT1": 1, b"DXT3": 2, b"DXT5": 3}[fourcc]
    bpb = 8 if n == 1 else 16
    faces = 6 if caps2 & 0x200 else 1
    face_size = 0
    mw, mh = w, h
    for _ in range(mips):
        face_size += max(1, (mw + 3) // 4) * max(1, (mh + 3) // 4) * bpb
        mw, mh = max(1, mw // 2), max(1, mh // 2)
    out = []
    for f in range(faces):
        off = 128 + f * face_size
        im = Image.frombytes("RGBA", (w, h), b[off : off + (w // 4) * (h // 4) * bpb], "bcn", n)
        out.append(im)
    return out


def main(root):
    os.chdir(root)
    base = "hd-pack/bakeoff/inputs"
    for sub in ("r24", "textures", "synthetic"):
        os.makedirs(f"{base}/{sub}", exist_ok=True)
    for src, name in R24:
        Image.open(f"hd-pack/r24-orig/{src}.png").save(f"{base}/r24/{name}.png")

    tex = "recompose/games/CatInTheHat/Textures"
    for i, im in enumerate(dds_faces(f"{tex}/room-dxt5.dds")):
        im.save(f"{base}/textures/room-dxt5_face{i}.png")
    for im in dds_faces(f"{tex}/rainbowfilm_smooth.dds"):
        im.save(f"{base}/textures/rainbowfilm_smooth.png")
    raw = np.frombuffer(open(f"{tex}/hazen.raw", "rb").read(), np.uint8).reshape(64, 64, 4)
    Image.fromarray(np.ascontiguousarray(raw[:, :, [2, 1, 0, 3]]), "RGBA").save(f"{base}/textures/hazen.png")

    for src, box, name in SYN:
        im = Image.open(src).convert("RGB").crop(box).resize((256, 256), Image.LANCZOS)
        quant(im, False).save(f"{base}/synthetic/{name}_q256.png")
        quant(im, True).save(f"{base}/synthetic/{name}_q256fs.png")
    # tileable: mirror a 128 px wallpaper crop into a seamless 256 tile, then quantise
    im = Image.open(SYN[0][0]).convert("RGB").crop((40, 120, 296, 376)).resize((128, 128), Image.LANCZOS)
    a = np.asarray(im)
    t = np.vstack([np.hstack([a, a[:, ::-1]]), np.hstack([a[::-1], a[::-1, ::-1]])])
    quant(Image.fromarray(t), False).save(f"{base}/synthetic/tileable-wallpaper_q256.png")
    print("test set written to", base)


if __name__ == "__main__":
    main(sys.argv[1])
