"""Build a Two Worlds .lan string table from a UTF-8 text file of `key = text` lines (# starts a comment).
The game loads every Language\\*.lan in its archives, so a mod can add its own keys in its own .lan file.

usage: python make_lan.py <strings.txt> <out.lan>

Format (see lanread.py): 'LAN\\0', u32 version 3, u32 count, then per entry u32 key length + ASCII key,
u32 text length in UTF-16 code units + UTF-16LE text; then an empty second table (u32 0, u32 0).
"""
import struct
import sys


def build(pairs):
    out = bytearray(b'LAN\x00' + struct.pack('<2I', 3, len(pairs)))
    for k, v in pairs:
        kb = k.encode('ascii')
        vb = v.encode('utf-16-le')
        out += struct.pack('<I', len(kb)) + kb + struct.pack('<I', len(vb) // 2) + vb
    out += struct.pack('<2I', 0, 0)
    return bytes(out)


def parse(text):
    pairs = []
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith('#'):
            continue
        if '=' not in line:
            sys.exit(f'line {n}: expected key = text')
        k, v = (s.strip() for s in line.split('=', 1))
        if not k.startswith('translate'):
            sys.exit(f'line {n}: keys start with "translate"')
        pairs.append((k, v))
    return pairs


def main():
    pairs = parse(open(sys.argv[1], encoding='utf-8').read())
    open(sys.argv[2], 'wb').write(build(pairs))
    print(f'{sys.argv[2]}: {len(pairs)} strings')


if __name__ == '__main__':
    main()
