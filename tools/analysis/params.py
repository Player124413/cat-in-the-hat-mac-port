#!/usr/bin/env python3
"""List the game's 'param edit' tweakables (static registrations calling sub_00026CB0 / sub_00026D30):
name, variable address, type string, size, count, description, and the initial value from the XBE.
Usage: python3 -I params.py [filter-substring]"""
import json, os, re, struct, sys
BASE = os.path.expanduser("~/cat-in-the-hat-port/recompose/games")
ASM = BASE + "/_pipeline/catinthehat/out/disasm/asm/text.asm"
XBE = BASE + "/CatInTheHat/default.xbe"
xbe = open(XBE, "rb").read()
base = struct.unpack_from("<I", xbe, 0x104)[0]
nsec, secaddr = struct.unpack_from("<II", xbe, 0x11C)
secs = []
for i in range(nsec):
    o = secaddr - base + 56 * i
    fl, va, vs, raw, rs = struct.unpack_from("<IIIII", xbe, o)
    secs.append((va, vs, raw, rs))
def rd(va, n):
    for s_va, vs, raw, rs in secs:
        if s_va <= va < s_va + vs:
            off = va - s_va
            if off + n <= rs: return xbe[raw + off: raw + off + n]
            return b"\0" * n  # BSS
    return None
def cstr(va):
    b = rd(va, 200) or b""
    return b.split(b"\0")[0].decode("latin1")
pushes = []
out = []
for line in open(ASM):
    m = re.match(r"\s+0x([0-9A-F]+)\s+\S+\s+(\w+)\s+(.*?)\s*(;.*)?$", line)
    if not m: continue
    op, arg = m.group(2), m.group(3)
    if op == "push": pushes.append(arg)
    elif op == "mov" and arg.startswith("ecx,"): pass
    elif op == "call" and arg in ("0x26cb0", "0x26d30"):
        p = pushes[-7:]
        try:
            if arg == "0x26cb0":
                desc, cnt, size, typ, name, var, grp = [int(x, 16) if x.startswith("0x") else int(x) for x in p]
                tname = cstr(typ); sz = size
                raw = rd(var, sz * min(cnt, 4)) or b""
                if tname.startswith("float"): val = struct.unpack("<%df" % (len(raw) // 4), raw)
                elif sz == 4: val = struct.unpack("<%di" % (len(raw) // 4), raw)
                elif sz == 2: val = struct.unpack("<%dh" % (len(raw) // 2), raw)
                elif sz == 1: val = tuple(raw)
                else: val = raw.hex()
                out.append((cstr(name), var, tname, size, cnt, val, cstr(desc)))
            else:
                p = pushes[-3:]
                var, size, name = [int(x, 16) if x.startswith("0x") else int(x) for x in p]
                out.append((cstr(name), var, "struct", size, 1, (rd(var, min(size, 64)) or b"").hex(), ""))
        except Exception as e:
            pass
        pushes = []
    elif op in ("ret",): pushes = []
flt = sys.argv[1].lower() if len(sys.argv) > 1 else ""
for name, var, t, size, cnt, val, desc in out:
    if flt and flt not in name.lower() and flt not in desc.lower(): continue
    print("%-34s @0x%08X %-8s %dx%d init=%s  %s" % (name, var, t, size, cnt, val, desc[:90]))
