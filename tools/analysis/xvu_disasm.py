#!/usr/bin/env python3
"""Disassemble Xbox compiled vertex shaders (.xvu: u16 0x2078, u16 count, count x 16-byte NV2A ops).
Usage: python3 -I xvu_disasm.py path/to/shader.xvu [...]
Constant indices are printed in D3D numbering (hardware index - 96), so c[-38] is the XDK
screen-scale constant. Field layout follows the NV2A vertex program encoding used by xemu/Cxbx."""
import struct, sys

MAC = ["NOP","MOV","MUL","ADD","MAD","DP3","DPH","DP4","DST","MIN","MAX","SLT","SGE","ARL","?14","?15"]
ILU = ["NOP","MOV","RCP","RCC","RSQ","EXP","LOG","LIT"]
OREG = {0:"oPos",3:"oD0",4:"oD1",5:"oFog",6:"oPts",7:"oB0",8:"oB1",9:"oT0",10:"oT1",11:"oT2",12:"oT3"}
# Input register names in the order the XDK vertex declaration usually assigns them
SW = "xyzw"

def f(d, word, pos, size):
    return (d[word] >> pos) & ((1 << size) - 1)

def swz(x, y, z, w):
    s = SW[x] + SW[y] + SW[z] + SW[w]
    if s == "xyzw": return ""
    if len(set(s)) == 1: return "." + s[0]
    return "." + s

def mask(m):
    if m == 0xF: return ""
    return "." + "".join(c for c, b in zip("xyzw", (8, 4, 2, 1)) if m & b)

def src(d, which):
    if which == "A":
        neg = f(d,1,8,1); sx,sy,sz,sw_ = f(d,1,6,2),f(d,1,4,2),f(d,1,2,2),f(d,1,0,2)
        r = f(d,2,28,4); mux = f(d,2,26,2)
    elif which == "B":
        neg = f(d,2,25,1); sx,sy,sz,sw_ = f(d,2,23,2),f(d,2,21,2),f(d,2,19,2),f(d,2,17,2)
        r = f(d,2,13,4); mux = f(d,2,11,2)
    else:
        neg = f(d,2,10,1); sx,sy,sz,sw_ = f(d,2,8,2),f(d,2,6,2),f(d,2,4,2),f(d,2,2,2)
        r = (f(d,2,0,2) << 2) | f(d,3,30,2); mux = f(d,3,28,2)
    if mux == 1: name = "r%d" % r if r != 12 else "r12(oPos)"
    elif mux == 2: name = "v%d" % f(d,1,9,4)
    elif mux == 3:
        c = f(d,1,13,8) - 96
        name = ("c[a0.x%+d]" % c) if f(d,3,1,1) else "c[%d]" % c
    else: name = "?mux0"
    return ("-" if neg else "") + name + swz(sx,sy,sz,sw_)

NARGS_MAC = {1:"A",2:"AB",3:"AC",4:"ABC",5:"AB",6:"AB",7:"AB",8:"AB",9:"AB",10:"AB",11:"AB",12:"AB",13:"A"}
NARGS_ILU = "C"

def disasm(d):
    mac = f(d,1,21,4); ilu = f(d,1,25,3)
    macmask = f(d,3,24,4); outr = f(d,3,20,4); ilumask = f(d,3,16,4)
    omask = f(d,3,12,4); orb = f(d,3,11,1); oaddr = f(d,3,3,8); omux = f(d,3,2,1)
    final = f(d,3,0,1)
    lines = []
    # output register / constant write destination
    if orb: odst = OREG.get(oaddr, "o?%d" % oaddr)
    else: odst = "c[%d]" % (oaddr - 96)
    if mac:
        dsts = []
        if mac == 13: dsts.append("a0.x")
        elif macmask: dsts.append("r%d%s" % (outr, mask(macmask)))
        if omask and omux == 0: dsts.append(odst + mask(omask))
        args = ", ".join(src(d, k) for k in NARGS_MAC.get(mac, ""))
        for dst in dsts or ["(none)"]:
            lines.append("%-4s %s, %s" % (MAC[mac], dst, args))
    if ilu:
        dsts = []
        r = 1 if mac else outr
        if ilumask: dsts.append("r%d%s" % (r, mask(ilumask)))
        if omask and omux == 1: dsts.append(odst + mask(omask))
        for dst in dsts or ["(none)"]:
            lines.append("%-4s %s, %s" % (ILU[ilu], dst, src(d, "C")))
    if not lines: lines.append("NOP")
    return lines, final

def main(paths):
    for p in paths:
        data = open(p, "rb").read()
        ver, n = struct.unpack_from("<HH", data, 0)
        print("; %s  version 0x%04x  %d instructions" % (p, ver, n))
        for i in range(n):
            d = struct.unpack_from("<4I", data, 4 + 16 * i)
            lines, final = disasm(d)
            for j, l in enumerate(lines):
                tag = "%3d" % i if j == 0 else "   "
                print("%s  %-44s%s" % (tag, l, "  ; END" if final and j == len(lines) - 1 else ""))
        print()

if __name__ == "__main__":
    main(sys.argv[1:])
