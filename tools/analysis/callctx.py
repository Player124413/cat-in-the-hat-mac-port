#!/usr/bin/env python3
"""Print every call site of given functions in text.asm with N preceding instructions.
Usage: python3 -I callctx.py <N> <hexaddr> [...]   e.g. callctx.py 6 0x16e360 0x16e3b0"""
import os, re, sys
ASM = os.path.expanduser("~/cat-in-the-hat-port/recompose/games/_pipeline/catinthehat/out/disasm/asm/text.asm")
n = int(sys.argv[1]); targets = {"0x%x" % int(a, 16) for a in sys.argv[2:]}
hist, func = [], ""
for line in open(ASM):
    if re.match(r"^sub_[0-9A-F]+:", line): func = line.strip()[:-1]; hist = []; continue
    m = re.match(r"\s+0x([0-9A-F]+)\s+\S+\s+(\w+)\s+(.*?)\s*(;.*)?$", line)
    if not m: continue
    ins = "%s  %-6s %s" % (m.group(1), m.group(2), m.group(3))
    if m.group(2) == "call" and m.group(3) in targets:
        print("== %s call %s" % (func, m.group(3)))
        for h in hist[-n:]: print("     " + h)
        print("  -> " + ins)
    hist.append(ins)
