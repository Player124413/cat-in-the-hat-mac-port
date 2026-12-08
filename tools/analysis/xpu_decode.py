#!/usr/bin/env python3
"""Decode Xbox pixel shader definitions (.xpu: 'PSB0' + 240-byte D3DPIXELSHADERDEF) into formulas.
Usage: python3 -I xpu_decode.py path/to/shader.xpu [...]
Field order and bit layout follow the XDK D3DPIXELSHADERDEF / NV2A register combiners."""
import struct, sys

FIELDS = (["PSAlphaInputs%d" % i for i in range(8)] + ["PSFinalCombinerInputsABCD", "PSFinalCombinerInputsEFG"]
          + ["PSConstant0_%d" % i for i in range(8)] + ["PSConstant1_%d" % i for i in range(8)]
          + ["PSAlphaOutputs%d" % i for i in range(8)] + ["PSRGBInputs%d" % i for i in range(8)]
          + ["PSCompareMode", "PSFinalCombinerConstant0", "PSFinalCombinerConstant1"]
          + ["PSRGBOutputs%d" % i for i in range(8)]
          + ["PSCombinerCount", "PSTextureModes", "PSDotMapping", "PSInputTexture", "PSC0Mapping",
             "PSC1Mapping", "PSFinalCombinerConstants"])
REG = {0:"0",1:"c0",2:"c1",3:"fog",4:"v0",5:"v1",8:"t0",9:"t1",10:"t2",11:"t3",12:"r0",13:"r1",
       14:"(v1+r0)",15:"(E*F)"}
MAP = ["%s", "(1-%s)", "(2*%s-1)", "-(2*%s-1)", "(%s-0.5)", "-(%s-0.5)", "%s", "-%s"]
OMAP = {0:"", 1:" - 0.5", 2:" * 2", 3:" (x-0.5)*2", 4:" * 4", 6:" / 2"}
TEXMODE = ["none","project2d","project3d","cubemap","passthru","clipplane","bumpenvmap","bumpenvmap_lum",
           "brdf","dot_st","dot_zw","dot_rflct_diff","dot_rflct_spec","dot_stq","dpndnt_ar","dpndnt_gb",
           "dotproduct","dot_rflct_spec_const"]

def inp(b, alpha_ctx):
    r = b & 0xF; ch = (b >> 4) & 1; m = (b >> 5) & 7
    name = REG.get(r, "?r%d" % r)
    if name == "0":
        return {0:"0", 1:"1", 2:"-1", 3:"1", 4:"-0.5", 5:"0.5", 6:"0", 7:"0"}[m]
    if alpha_ctx: name += ".a" if ch else ".b"
    else: name += ".a" if ch else ".rgb"
    return MAP[m] % name

def outs(v, alpha):
    cd = v & 0xF; ab = (v >> 4) & 0xF; sm = (v >> 8) & 0xF; fl = v >> 12
    return dict(cd=cd, ab=ab, sum=sm, cd_dot=bool(fl & 1), ab_dot=bool(fl & 2), mux=bool(fl & 4),
                omap=(fl >> 3) & 7, ab_b2a=bool(fl & 0x80), cd_b2a=bool(fl & 0x40))

def stage(inputs, outputs, alpha):
    a, b, c, d = [inp((inputs >> s) & 0xFF, alpha) for s in (24, 16, 8, 0)]
    o = outs(outputs, alpha)
    lines = []
    sc = OMAP.get(o["omap"], " ?map%d" % o["omap"])
    ab = "dot(%s, %s)" % (a, b) if o["ab_dot"] else "%s * %s" % (a, b)
    cd = "dot(%s, %s)" % (c, d) if o["cd_dot"] else "%s * %s" % (c, d)
    ch = ".a" if alpha else ".rgb"
    if o["ab"]: lines.append("%s%s = %s%s" % (REG[o["ab"]], ch, ab, sc) + ("  (blue->alpha)" if o["ab_b2a"] else ""))
    if o["cd"]: lines.append("%s%s = %s%s" % (REG[o["cd"]], ch, cd, sc) + ("  (blue->alpha)" if o["cd_b2a"] else ""))
    if o["sum"]:
        if o["mux"]: lines.append("%s%s = (r0.a >= 0.5 ? %s : %s)%s" % (REG[o["sum"]], ch, cd, ab, sc))
        else: lines.append("%s%s = %s + %s%s" % (REG[o["sum"]], ch, ab, cd, sc))
    return lines

def main(paths):
    for p in paths:
        data = open(p, "rb").read()
        assert data[:4] == b"PSB0", "not a PSB0 file"
        v = dict(zip(FIELDS, struct.unpack_from("<60I", data, 4)))
        n = v["PSCombinerCount"] & 0xFF
        print("== %s" % p)
        tm = v["PSTextureModes"]
        print("  texture modes: " + ", ".join("t%d=%s" % (i, TEXMODE[(tm >> (5 * i)) & 0x1F]) for i in range(4)))
        print("  dot mapping 0x%x, input texture 0x%x, compare mode 0x%x" % (v["PSDotMapping"], v["PSInputTexture"], v["PSCompareMode"]))
        print("  combiner count %d (flags 0x%x); C0 map 0x%08x C1 map 0x%08x final consts 0x%08x" % (
            n, v["PSCombinerCount"] >> 8, v["PSC0Mapping"], v["PSC1Mapping"], v["PSFinalCombinerConstants"]))
        for i in range(n):
            print("  stage %d   c0=%08x c1=%08x" % (i, v["PSConstant0_%d" % i], v["PSConstant1_%d" % i]))
            for l in stage(v["PSRGBInputs%d" % i], v["PSRGBOutputs%d" % i], False): print("    " + l)
            for l in stage(v["PSAlphaInputs%d" % i], v["PSAlphaOutputs%d" % i], True): print("    " + l)
        abcd = v["PSFinalCombinerInputsABCD"]; efg = v["PSFinalCombinerInputsEFG"]
        A, B, C, D = [inp((abcd >> s) & 0xFF, False) for s in (24, 16, 8, 0)]
        E, F, G = [inp((efg >> s) & 0xFF, False) for s in (24, 16, 8)]
        G = inp((efg >> 8) & 0xFF, True)
        fl = efg & 0xFF
        print("  final: E*F = %s * %s" % (E, F))
        print("  final: out.rgb = lerp(%s, %s, %s) + %s   [A*B + (1-A)*C + D]" % (C, B, A, D))
        print("  final: out.a   = %s   flags 0x%02x%s" % (G, fl, " (clamp v1+r0)" if fl & 0x80 else ""))
        print("  final consts c0=%08x c1=%08x" % (v["PSFinalCombinerConstant0"], v["PSFinalCombinerConstant1"]))
        print()

if __name__ == "__main__":
    main(sys.argv[1:])
