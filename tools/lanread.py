"""Read a Two Worlds .lan string table: 'LAN\\0', u32 version, u32 count, then per entry
u32 key length + ASCII key, u32 text length (UTF-16 code units) + UTF-16LE text.
usage: python lanread.py <file.lan> [key substring ...]"""
import struct
import sys


def read(path):
    d = open(path, 'rb').read()
    assert d[:4] == b'LAN\x00'
    ver, n = struct.unpack_from('<2I', d, 4)
    o, out = 12, {}
    for _ in range(n):
        kl = struct.unpack_from('<I', d, o)[0]; o += 4
        k = d[o:o + kl].decode('latin-1'); o += kl
        tl = struct.unpack_from('<I', d, o)[0]; o += 4
        out[k] = d[o:o + tl * 2].decode('utf-16-le'); o += tl * 2
    out["__end__"] = (o, len(d), d[o:o + 48])
    return ver, out


if __name__ == '__main__':
    ver, t = read(sys.argv[1])
    print(f'version {ver}, {len(t)} strings')
    for k, v in t.items():
        if any(s.lower() in k.lower() for s in sys.argv[2:]):
            print(f'{k} = {v!r}')
