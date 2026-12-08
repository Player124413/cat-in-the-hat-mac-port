#!/usr/bin/env python3
"""Read initial values from default.xbe at virtual addresses (BSS reads as zero).
Usage: python3 -I xbe_read.py <f|i|u|h|s> <hexaddr> [count]   f=float32 i=int32 u=uint32(hex) h=hexdump s=string"""
import os, struct, sys
XBE = os.path.expanduser("~/cat-in-the-hat-port/recompose/games/CatInTheHat/default.xbe")
x = open(XBE, "rb").read()
base = struct.unpack_from("<I", x, 0x104)[0]
nsec, secaddr = struct.unpack_from("<II", x, 0x11C)
secs = [struct.unpack_from("<IIIII", x, secaddr - base + 56 * i) for i in range(nsec)]
def rd(va, n):
    for fl, s_va, vs, raw, rs in secs:
        if s_va <= va < s_va + vs:
            off = va - s_va
            b = x[raw + off: raw + min(off + n, rs)] if off < rs else b""
            return b + b"\0" * (n - len(b))
    raise SystemExit("0x%x not in any section" % va)
kind, va = sys.argv[1], int(sys.argv[2], 16)
cnt = int(sys.argv[3]) if len(sys.argv) > 3 else 1
if kind == "s": print(rd(va, 256).split(b"\0")[0].decode("latin1"))
elif kind == "h": print(rd(va, cnt).hex(" "))
else:
    fmt = {"f": "f", "i": "i", "u": "I"}[kind]
    vals = struct.unpack("<%d%s" % (cnt, fmt), rd(va, 4 * cnt))
    print(" ".join(("0x%08x" % v) if kind == "u" else repr(v) for v in vals))
