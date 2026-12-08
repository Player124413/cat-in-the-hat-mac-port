#!/usr/bin/env python3
"""List or extract entries of the game's .wad/.inf archives (.inf: 24-byte records u32 sector, u32 size, char[16] name).
Usage: python3 -I wad.py list  <file.inf>
       python3 -I wad.py get   <file.inf> <entry-name> <out-path>   (writes one entry to a local file)
       python3 -I wad.py dump  <file.inf> <out-dir> [ext]            (writes every entry, optionally one extension)"""
import os, struct, sys
def entries(inf):
    d = open(inf, "rb").read()
    for i in range(len(d) // 24):
        sec, size = struct.unpack_from("<II", d, 24 * i)
        yield d[24 * i + 8: 24 * i + 24].split(b"\0")[0].decode("latin1"), sec * 2048, size
def wadpath(inf):
    for ext in (".wad", ".WAD"):
        p = os.path.splitext(inf)[0] + ext
        if os.path.exists(p): return p
def main():
    cmd, inf = sys.argv[1], sys.argv[2]
    if cmd == "list":
        for n, off, size in entries(inf): print("%-16s off=0x%08x size=%d" % (n, off, size))
        return
    w = open(wadpath(inf), "rb")
    for n, off, size in entries(inf):
        if cmd == "get" and n.lower() != sys.argv[3].lower(): continue
        if cmd == "dump" and len(sys.argv) > 4 and not n.lower().endswith(sys.argv[4].lower()): continue
        w.seek(off); data = w.read(size)
        out = sys.argv[4] if cmd == "get" else os.path.join(sys.argv[3], n)
        open(out, "wb").write(data)
main()
