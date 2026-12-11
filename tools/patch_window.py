"""Windowed-mode fixes for TwoWorlds.exe v1.7 (for a borderless window at desktop size, see tw-borderless.ps1).

usage: python patch_window.py apply|remove|check <TwoWorlds.exe>

1. Start-up check lets the windowed mode be as large as the desktop (func 0x449BC0).
2. The windowed resolution menu lists modes as large as the desktop (func 0x44AEB0).
3. The Windows key is not blocked (DirectInput SetCooperativeLevel without DISCL_NOWINKEY).
Every original byte is checked first; nothing is written on a mismatch.
"""
import sys

TEXT_VA, TEXT_RAW = 0x401000, 0x400

PATCHES = [
    ('window <= desktop width', 0x449BFD, '7d10', '9090'),
    ('window <= desktop height', 0x449C0D, '7c03', 'eb03'),
    ('menu width', 0x44B164, '0f8d43020000', '909090909090'),
    ('menu height', 0x44B171, '0f8d36020000', '909090909090'),
    ('mouse: no NOWINKEY', 0x6DEF37, '6a15', '6a05'),
    ('keyboard: no NOWINKEY', 0x6DEFE8, '6a16', '6a06'),
]


def off(va):
    return va - TEXT_VA + TEXT_RAW


def state(exe):
    out = []
    for name, va, old, new in PATCHES:
        cur = bytes(exe[off(va):off(va) + len(old) // 2])
        out.append('new' if cur.hex() == new else 'old' if cur.hex() == old else 'unknown')
    return out


def main():
    mode, path = sys.argv[1], sys.argv[2]
    exe = bytearray(open(path, 'rb').read())
    st = state(exe)
    if mode == 'check':
        print('applied' if all(s == 'new' for s in st) else 'not applied' if all(s == 'old' for s in st)
              else 'mixed/unknown: ' + ', '.join('%s=%s' % (p[0], s) for p, s in zip(PATCHES, st)))
        return
    if 'unknown' in st:
        sys.exit('unexpected bytes; nothing changed')
    want = 'new' if mode == 'apply' else 'old'
    if all(s == want for s in st):
        print('already ' + ('applied' if mode == 'apply' else 'removed'))
        return
    for name, va, old, new in PATCHES:
        b = bytes.fromhex(new if mode == 'apply' else old)
        exe[off(va):off(va) + len(b)] = b
    open(path, 'wb').write(exe)
    print(mode, 'done:', len(PATCHES), 'patches')


if __name__ == '__main__':
    main()
