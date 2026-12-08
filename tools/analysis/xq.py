#!/usr/bin/env python3
"""Query the Recompose disassembly of Cat in the Hat (read-only).
Usage: python3 -I xq.py refs <hexaddr> [...]   who references an address (with containing function)
       python3 -I xq.py func <hexaddr>          print the asm of the function containing an address
       python3 -I xq.py callers <hexaddr>       callers of the function starting at address
       python3 -I xq.py range <lo> <hi>         all references into [lo, hi) grouped by target"""
import json, os, sys, bisect, pickle
BASE = os.path.expanduser("~/cat-in-the-hat-port/recompose/games/_pipeline/catinthehat/out/disasm")
CACHE = os.path.join(os.environ.get("TMPDIR", "/tmp"), "cith_xq_cache.pkl")

def load():
    if os.path.exists(CACHE):
        return pickle.load(open(CACHE, "rb"))
    funcs = json.load(open(os.path.join(BASE, "functions.json")))
    fl = sorted((int(f["start"], 16), int(f["end"], 16), f["section"]) for f in funcs)
    xr = json.load(open(os.path.join(BASE, "xrefs.json")))
    to = {}
    for x in xr:
        to.setdefault(int(x["to"], 16), []).append((int(x["from"], 16), x["type"]))
    db = (fl, to)
    pickle.dump(db, open(CACHE, "wb"))
    return db

def containing(fl, a):
    i = bisect.bisect_right([f[0] for f in fl], a) - 1
    if i >= 0 and fl[i][0] <= a < max(fl[i][1], fl[i][0] + 1): return fl[i]
    return None

SECFILE = {".text": "text.asm", "D3D": "D3D.asm", "D3DX": "D3DX.asm", "XGRPH": "XGRPH.asm"}

def func_text(f):
    path = os.path.join(BASE, "asm", SECFILE.get(f[2], "text.asm"))
    out, on = [], False
    key = "sub_%08X:" % f[0]
    for line in open(path):
        if line.startswith(key): on = True
        elif on and line.startswith("; Function:"): break
        if on: out.append(line.rstrip())
    return "\n".join(out)

def main():
    fl, to = load()
    cmd = sys.argv[1]
    if cmd == "refs":
        for h in sys.argv[2:]:
            a = int(h, 16)
            for frm, t in sorted(to.get(a, [])):
                f = containing(fl, frm)
                print("0x%08X %-10s in sub_%08X" % (frm, t, f[0] if f else 0))
    elif cmd == "func":
        f = containing(fl, int(sys.argv[2], 16)); print(func_text(f))
    elif cmd == "callers":
        a = int(sys.argv[2], 16)
        s = sorted({containing(fl, frm)[0] for frm, t in to.get(a, []) if containing(fl, frm)})
        print(" ".join("sub_%08X" % x for x in s))
    elif cmd == "range":
        lo, hi = int(sys.argv[2], 16), int(sys.argv[3], 16)
        for a in sorted(k for k in to if lo <= k < hi):
            fs = sorted({"sub_%08X" % containing(fl, frm)[0] for frm, t in to[a] if containing(fl, frm)})
            print("0x%08X  %3d refs  %s" % (a, len(to[a]), " ".join(fs[:8]) + (" ..." if len(fs) > 8 else "")))

main()
