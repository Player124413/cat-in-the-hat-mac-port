# Read-only XDVDFS (xiso) lister / extractor. Usage: xdvdfs_ls.py ISO [outdir pattern...]
import sys, struct, os, fnmatch
iso = open(sys.argv[1], 'rb')
S = 2048
def rd(off, n): iso.seek(off); return iso.read(n)
vd = rd(32*S, 0x800)
assert vd[:20] == b'MICROSOFT*XBOX*MEDIA'
root_sec, root_size = struct.unpack_from('<II', vd, 20)
files = []
def walk(sec, size, path):
    if size == 0: return
    data = rd(sec*S, size)
    def node(off):
        if off*4 + 14 > len(data): return
        l, r, start, fsize, attr, nlen = struct.unpack_from('<HHIIBB', data, off*4)
        if l == 0xFFFF: return
        name = data[off*4+14: off*4+14+nlen].decode('latin1')
        p = path + '/' + name
        if attr & 0x10: walk(start, fsize, p)
        else: files.append((p, start, fsize))
        if l: node(l)
        if r: node(r)
    node(0)
walk(root_sec, root_size, '')
files.sort()
if len(sys.argv) > 2:
    out = sys.argv[2]; pats = sys.argv[3:]
    for p, st, sz in files:
        if any(fnmatch.fnmatch(p, pat) for pat in pats):
            dst = os.path.join(out, p.lstrip('/'))
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            with open(dst, 'wb') as f: f.write(rd(st*S, sz))
            print('extracted', p, sz)
else:
    for p, st, sz in files: print(f'{sz:>12} {p}')
    print('files', len(files), 'total', sum(f[2] for f in files))
