#!/usr/bin/env python3
"""List or extract the textures in a level .BLT texture bundle (loader: sub_000F07F0).
Usage: python3 -I blt.py list <file.BLT>
       python3 -I blt.py png  <file.BLT> <index> <out.png>     (top mip only; unswizzles)
Layout (from the loader): 16-byte header {u32 magic&0xFFFFFF==0x300, u32 texTableOff, u32 nameTableOff,
u16 texCount, u16 nameCount}; pixel data starts at align128(16+20*(texCount+nameCount)) and is packed
in table order; tables sit at the end of the file. Texture entry (20 bytes): u32 dataOff, u32 paletteOff (0 = none),
u16 w, u16 h, u16 log2w, u16 log2h, u16 ?, u8 D3DFORMAT, u8 mipLevels-1. Paletted (P8, 0x0B) entries
have their 1024-byte D3DCOLOR palette just before the pixels (at paletteOff). Name entry (20 bytes): char[16], u32 texIndex."""
import struct, sys, zlib

FMT = {0x0B: ('P8', 1), 0x3C: ('R8G8B8A8', 4), 0x06: ('A8R8G8B8', 4), 0x07: ('X8R8G8B8', 4),
       0x3A: ('A8B8G8R8', 4), 0x3B: ('B8G8R8A8', 4)}

def parse(path):
    d = open(path, 'rb').read()
    magic, toff, noff, n, nn = struct.unpack_from('<IIIHH', d, 0)
    assert magic & 0xFFFFFF == 0x300, 'not a BLT'
    names = {}
    for i in range(nn):
        nm, idx = struct.unpack_from('<16sI', d, noff + 20 * i)
        names[idx] = nm.split(b'\0')[0].decode('latin-1')
    texs = []
    for i in range(n):
        off, pal, w, h, lw, lh, unk, fmt, lv = struct.unpack_from('<IIHHHHHBB', d, toff + 20 * i)
        texs.append(dict(i=i, off=off, pal=pal, w=w, h=h, unk=unk, fmt=fmt, levels=lv + 1, name=names.get(i, '')))
    return d, texs

def deswizzle(src, w, h, bpp):
    out = bytearray(w * h * bpp)
    def morton(x, y):
        r, bit, sx, sy = 0, 0, w, h
        b = 0
        while sx > 1 or sy > 1:
            if sx > 1:
                r |= (x & 1) << b; x >>= 1; b += 1; sx >>= 1
            if sy > 1:
                r |= (y & 1) << b; y >>= 1; b += 1; sy >>= 1
        return r
    for y in range(h):
        for x in range(w):
            s = morton(x, y) * bpp
            o = (y * w + x) * bpp
            out[o:o + bpp] = src[s:s + bpp]
    return out

def png(path, w, h, rgba):
    raw = b''.join(b'\0' + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))
    def chunk(t, b):
        return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b) & 0xffffffff)
    open(path, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0))
                           + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))

def main():
    cmd, path = sys.argv[1], sys.argv[2]
    d, texs = parse(path)
    if cmd == 'list':
        for t in texs:
            f = FMT.get(t['fmt'], ('fmt%02x' % t['fmt'], 0))[0]
            print('%4d off=0x%07x %4dx%-4d %-9s mips=%d pal=%d %s' % (t['i'], t['off'], t['w'], t['h'], f,
                                                                    t['levels'], 1 if t['pal'] else 0, t['name']))
        return
    t = texs[int(sys.argv[3])]
    w, h, off = t['w'], t['h'], t['off']
    if t['fmt'] == 0x0B:
        pal = d[t['pal']:t['pal'] + 1024]; idx = deswizzle(d[off:off + w * h], w, h, 1)
        rgba = bytearray()
        for p in idx:  # palette entries are D3DCOLOR (B,G,R,A in memory)
            b, g, r, a = pal[p * 4:p * 4 + 4]; rgba += bytes((r, g, b, a))
    elif t['fmt'] == 0x3C:  # R8G8B8A8: memory order A,B,G,R
        px = deswizzle(d[off:off + w * h * 4], w, h, 4); rgba = bytearray()
        for k in range(0, len(px), 4):
            a, b, g, r = px[k:k + 4]; rgba += bytes((r, g, b, a))
    else:
        sys.exit('format 0x%02x not handled' % t['fmt'])
    png(sys.argv[4], w, h, rgba)

if __name__ == '__main__':
    main()
