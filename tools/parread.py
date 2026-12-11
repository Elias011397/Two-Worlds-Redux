"""Read object records of Two Worlds TwoWorlds.par (reverse-engineered, partial).
record: int len, name, u16 nFields, u16 ?, u16 ?, nFields type bytes, then one value per field:
type 3 = string (int len + bytes), others = int32.
usage: python parread.py <par> NAME [NAME...]   (prefix match with a trailing *)"""
import re
import struct
import sys


def records(d):
    for m in re.finditer(rb'[\x02-\x40]\x00\x00\x00([A-Z][A-Z0-9_]{1,63})\x00', d):
        n = m.group(1)
        if d[m.start()] != len(n) + 1 and d[m.start()] != len(n):
            continue
        yield m.group(1).decode(), m.end()


def parse(d, o):
    nf, a, b = struct.unpack_from('<3H', d, o)
    o += 6
    types = d[o:o + nf]
    o += nf
    vals = []
    for t in types:
        if t == 3:
            n = struct.unpack_from('<I', d, o)[0]
            vals.append(d[o + 4:o + 4 + n].decode('latin1'))
            o += 4 + n
        else:
            vals.append(struct.unpack_from('<i', d, o)[0])
            o += 4
    return nf, a, b, types, vals


def main():
    d = open(sys.argv[1], 'rb').read()
    pats = sys.argv[2:]
    for name, o in records(d):
        if not any(name == p or (p.endswith('*') and name.startswith(p[:-1])) for p in pats):
            continue
        try:
            nf, a, b, types, vals = parse(d, o)
        except Exception as e:
            print(name, 'ERR', e)
            continue
        print(f'{name} @{o:#x} n={nf} {a} {b}')
        print('   ', ' '.join(f'{i}:{t}={v if not isinstance(v, int) or abs(v) < 65536 else hex(v)}' for i, (t, v) in enumerate(zip(types, vals))))


if __name__ == '__main__':
    main()
