"""Make TwoWorlds.exe (v1.7) safe for a hero with more than 3 spell slot records (spell pages, overlay d3d9.dll).

usage: python patch_spellpages.py apply|remove|check <TwoWorlds.exe>

The engine casts and shows only slot records 0..2; the overlay keeps the other pages in records 3..N. Loops that walk
every record are cut to the first 3 (each has a count > 0 guard before it, and count is 0 or 3 for other units):
  A  0x58BDF3 requirement check after equip/stat changes: could loop forever on a hidden booster with unmet needs
  A2 0x59116B remove-from-slot refused slots above 2: now any slot below the count (script RemoveItem, the check above)
  B  0x65EF55 command list: hidden spells would appear as greyed buttons on the bar
  C  0x65EDA3 mana-change hook: one script call per record each mana tick (75 instead of 3)
  E  0x5EBE83 shortcut display: a shortcut to a hidden spell looks for it on the shown page only
See exe-spellpages-notes.txt.
"""
import sys

TEXT_VA, TEXT_RAW = 0x401000, 0x400

PATCHES = [
    ('A', 0x58BDF3, '3bbeac050000', '83ff03909090'),
    ('A2', 0x59116B, '0f8722090000', '909090909090'),
    ('B', 0x65EF55, '3bb7ac050000', '83fe03909090'),
    ('C', 0x65EDA3, '3bbeac050000', '83ff03909090'),
    ('E', 0x5EBE83, '8b88ac050000' '05a4050000' '33ff' '85c9' '7e23' '8b4004' '83c004' '8d9b00000000',
                    '8b88ac050000' '8b80a8050000' '33ff' '83f903' '7e03' '6a03' '59' '85c9' '7e1a' '83c004'),
]


def off(va):
    return va - TEXT_VA + TEXT_RAW


def main():
    mode, path = sys.argv[1], sys.argv[2]
    exe = bytearray(open(path, 'rb').read())
    state = []
    for name, va, old, new in PATCHES:
        old, new = bytes.fromhex(old), bytes.fromhex(new)
        assert len(old) == len(new), name
        cur = bytes(exe[off(va):off(va) + len(old)])
        state.append('new' if cur == new else 'old' if cur == old else 'unknown')
    if mode == 'check':
        print('applied' if all(s == 'new' for s in state) else 'not applied' if all(s == 'old' for s in state)
              else 'mixed/unknown: ' + ' '.join('%s=%s' % (p[0], s) for p, s in zip(PATCHES, state)))
        return
    if 'unknown' in state:
        sys.exit('unexpected bytes (%s); nothing changed' % ' '.join('%s=%s' % (p[0], s) for p, s in zip(PATCHES, state)))
    want = 'new' if mode == 'apply' else 'old'
    if all(s == want for s in state):
        print('already ' + ('applied' if mode == 'apply' else 'removed'))
        return
    for name, va, old, new in PATCHES:
        b = bytes.fromhex(new if mode == 'apply' else old)
        exe[off(va):off(va) + len(b)] = b
    open(path, 'wb').write(exe)
    print(mode, 'done:', len(PATCHES), 'loop patches')


if __name__ == '__main__':
    main()
