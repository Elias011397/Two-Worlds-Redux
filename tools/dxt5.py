"""Minimal DXT5 (BC3) DDS + PNG helpers in pure Python (no image libraries needed).

  decode(dds_bytes) -> (w, h, bytearray RGBA)
  encode_blocks(dds_bytes, rgba, w, h, changed) -> new dds bytes: only the 4x4 blocks listed in `changed`
      (set of (bx, by)) are re-encoded; every other block keeps its original bytes.
  write_png(path, w, h, rgba) / read_png(path) -> (w, h, bytearray RGBA)  (8-bit RGBA/RGB, non-interlaced)
"""
import struct
import zlib

HDR = 128


def _c565(c):
    r, g, b = (c >> 11) & 31, (c >> 5) & 63, c & 31
    return (r << 3 | r >> 2, g << 2 | g >> 4, b << 3 | b >> 2)


def decode(dds):
    assert dds[:4] == b'DDS ' and dds[84:88] == b'DXT5', 'not a DXT5 DDS'
    h, w = struct.unpack_from('<2I', dds, 12)
    out = bytearray(w * h * 4)
    o = HDR
    for by in range(0, h, 4):
        for bx in range(0, w, 4):
            a0, a1 = dds[o], dds[o + 1]
            abits = int.from_bytes(dds[o + 2:o + 8], 'little')
            if a0 > a1:
                al = [a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
            else:
                al = [a0, a1] + [((5 - i) * a0 + i * a1) // 5 for i in range(1, 5)] + [0, 255]
            c0, c1 = struct.unpack_from('<2H', dds, o + 8)
            cbits = struct.unpack_from('<I', dds, o + 12)[0]
            p0, p1 = _c565(c0), _c565(c1)
            pal = [p0, p1, tuple((2 * a + b) // 3 for a, b in zip(p0, p1)), tuple((a + 2 * b) // 3 for a, b in zip(p0, p1))]
            for i in range(16):
                x, y = bx + (i & 3), by + (i >> 2)
                c = pal[(cbits >> (2 * i)) & 3]
                p = (y * w + x) * 4
                out[p:p + 3] = bytes(c)
                out[p + 3] = al[(abits >> (3 * i)) & 7]
            o += 16
    return w, h, out


def _to565(c):
    return (c[0] >> 3) << 11 | (c[1] >> 2) << 5 | (c[2] >> 3)


def _block(px):
    """Encode 16 RGBA pixels into a 16-byte DXT5 block (range fit along the principal colour axis)."""
    alphas = [p[3] for p in px]
    a0, a1 = max(alphas), min(alphas)
    if a0 == a1:
        abits = 0
    else:
        al = [a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
        abits = 0
        for i, a in enumerate(alphas):
            abits |= min(range(8), key=lambda k: abs(al[k] - a)) << (3 * i)
    # colour: endpoints = extremes of the projection onto the bounding-box diagonal
    lo = [min(p[k] for p in px) for k in range(3)]
    hi = [max(p[k] for p in px) for k in range(3)]
    ax = [hi[k] - lo[k] for k in range(3)]
    proj = [sum((p[k] - lo[k]) * ax[k] for k in range(3)) for p in px]
    e0 = px[proj.index(max(proj))][:3]
    e1 = px[proj.index(min(proj))][:3]
    c0, c1 = _to565(e0), _to565(e1)
    if c0 < c1:
        c0, c1 = c1, c0
    if c0 == c1:
        cbits = 0
    else:
        p0, p1 = _c565(c0), _c565(c1)
        pal = [p0, p1, tuple((2 * a + b) // 3 for a, b in zip(p0, p1)), tuple((a + 2 * b) // 3 for a, b in zip(p0, p1))]
        cbits = 0
        for i, p in enumerate(px):
            k = min(range(4), key=lambda j: sum((pal[j][m] - p[m]) ** 2 for m in range(3)))
            cbits |= k << (2 * i)
    return bytes([a0, a1]) + abits.to_bytes(6, 'little') + struct.pack('<2HI', c0, c1, cbits)


def encode_blocks(dds, rgba, w, h, changed):
    out = bytearray(dds)
    nbx = w // 4
    for bx, by in changed:
        px = []
        for i in range(16):
            p = ((by * 4 + (i >> 2)) * w + bx * 4 + (i & 3)) * 4
            px.append(tuple(rgba[p:p + 4]))
        o = HDR + (by * nbx + bx) * 16
        out[o:o + 16] = _block(px)
    return bytes(out)


def write_png(path, w, h, rgba, keep_alpha=True):
    if keep_alpha:
        raw = b''.join(b'\x00' + bytes(rgba[y * w * 4:(y + 1) * w * 4]) for y in range(h))
        ct = 6
    else:
        rows = []
        for y in range(h):
            r = rgba[y * w * 4:(y + 1) * w * 4]
            rows.append(b'\x00' + bytes(b for i, b in enumerate(r) if i & 3 != 3))
        raw = b''.join(rows)
        ct = 2

    def chunk(t, d):
        return struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    with open(path, 'wb') as f:
        f.write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>2I5B', w, h, 8, ct, 0, 0, 0))
                + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))


def read_png(path):
    d = open(path, 'rb').read()
    assert d[:8] == b'\x89PNG\r\n\x1a\n'
    o, idat = 8, b''
    while o < len(d):
        n = struct.unpack_from('>I', d, o)[0]
        t = d[o + 4:o + 8]
        if t == b'IHDR':
            w, h, bd, ct, _, _, il = struct.unpack_from('>2I5B', d, o + 8)
            assert bd == 8 and ct in (2, 6) and il == 0, 'need 8-bit RGB/RGBA, non-interlaced'
        elif t == b'IDAT':
            idat += d[o + 8:o + 8 + n]
        o += 12 + n
    bpp = 4 if ct == 6 else 3
    raw = zlib.decompress(idat)
    stride = w * bpp
    prev = bytearray(stride)
    out = bytearray()
    p = 0
    for _ in range(h):
        ft = raw[p]
        line = bytearray(raw[p + 1:p + 1 + stride])
        p += 1 + stride
        for i in range(stride):
            a = line[i - bpp] if i >= bpp else 0
            b = prev[i]
            c = prev[i - bpp] if i >= bpp else 0
            if ft == 1:
                line[i] = (line[i] + a) & 255
            elif ft == 2:
                line[i] = (line[i] + b) & 255
            elif ft == 3:
                line[i] = (line[i] + (a + b) // 2) & 255
            elif ft == 4:
                pa, pb, pc = abs(b - c), abs(a - c), abs(a + b - 2 * c)
                line[i] = (line[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        prev = line
        if bpp == 4:
            out += line
        else:
            for i in range(0, stride, 3):
                out += line[i:i + 3] + b'\xff'
    return w, h, out
