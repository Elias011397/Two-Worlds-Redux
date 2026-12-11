"""Post-compile fix for RPGCompute.eco built with the SDK 1.2 compiler.

v1.6's RPGCompute has two commands SDK 1.2's EarthC does not know: GetRegenerationHPMaxVal (slot 84) and
GetRegenerationManaMaxVal (slot 85), both (unit uUnit). The source declares them under the names of two slots
v1.6 leaves empty and the 1.2 compiler knows:
    command CanMakeActiveSkillOld(unit uUnit, int nA, int nB, unit uC, int nD)          -> slot 49 => 84
    command GetInventoryUnitStatTextOld(unit uUnit, int nA, int nB, int nC, stringW& s)  -> slot 75 => 85
(only uUnit is used). This script moves those two command-table entries to slots 84/85, empties 49/75 as in the
stock script, and turns their 5-parameter return (ret 0x18) into the 1-parameter one (ret 8) the engine expects.

usage: python ecofix_regen.py <tools_dir> <in.eco> <out.eco> [<stock.wd> to compare the body with the game's]
"""
import struct
import sys
import zlib

MOVES = ((49, 84), (75, 85))


def split(raw):
    d = zlib.decompressobj()
    head_plain = d.decompress(raw)
    rest = d.unused_data
    head_comp = raw[:len(raw) - len(rest)]
    return head_comp, zlib.decompress(rest)


def sections(body):
    """offsets of the command table (count word) and the code segment (count word) in an ECO body"""
    o = 12
    n = struct.unpack_from('<I', body, o)[0]; o += 4 + n                    # data segment
    for _ in range(2):                                                       # data / code pointers
        n = struct.unpack_from('<I', body, o)[0]; o += 4 + 4 * n
    n = struct.unpack_from('<I', body, o)[0]; o += 4 + 8 * n                # imports
    n = struct.unpack_from('<I', body, o)[0]; o += 4 + 4 * n                # states
    cmd = o
    n = struct.unpack_from('<I', body, o)[0]; o += 4 + 16 * n               # commands
    n = struct.unpack_from('<I', body, o)[0]; o += 4 + 4 * n                # events
    return cmd, o


def fix(body):
    assert body[:4] == b'ECO\x00'
    cmd, code = sections(body)
    n = struct.unpack_from('<I', body, cmd)[0]
    ents = [list(struct.unpack_from('<4I', body, cmd + 4 + 16 * i)) for i in range(n)]
    assert n == 84, f'expected 84 command slots from the SDK 1.2 compiler, found {n}'
    while len(ents) < 86:
        ents.append([0, 0, 0, 0])
    code_len = struct.unpack_from('<I', body, code)[0]
    code_seg = bytearray(body[code + 4:code + 4 + code_len])
    for src, dst in MOVES:
        e = ents[src]
        assert e[0] and ents[dst] == [0, 0, 0, 0], f'slot {src} empty or slot {dst} taken'
        # the routine's single 'ret 0x18' (5 params + context) -> 'ret 8' (1 param + context)
        end = code_seg.find(b'\xc2\x18\x00', e[0])
        assert 0 < end - e[0] < 200, f'ret of slot {src} not found'
        code_seg[end + 1] = 0x08
        ents[dst], ents[src] = e, [0, 0, 0, 0]
    table = struct.pack('<I', 86) + b''.join(struct.pack('<4I', *e) for e in ents)
    out = body[:cmd] + table + body[cmd + 4 + 16 * n:code + 4] + bytes(code_seg) + body[code + 4 + code_len:]
    return out


def main():
    sys.path.insert(0, sys.argv[1])
    raw = open(sys.argv[2], 'rb').read()
    head_comp, body = split(raw)
    new = fix(body)
    with open(sys.argv[3], 'wb') as f:
        f.write(head_comp + zlib.compress(new, 9))
    print(f'fixed {sys.argv[2]} -> {sys.argv[3]}: slots 49->84, 75->85, body {len(body)} -> {len(new)} bytes')
    if len(sys.argv) > 4:
        from wdlib import Wd
        stock = Wd(sys.argv[4]).read('scripts\\rpgcompute\\rpgcompute.eco')
        _, sbody = split(stock) if stock[:4] != b'ECO\x00' else (None, stock)
        if sbody[:4] != b'ECO\x00':
            sbody = stock
        print('identical to the game\'s RPGCompute body' if sbody == new else
              f'DIFFERENT from the game\'s body ({len(sbody)} vs {len(new)} bytes)')


if __name__ == '__main__':
    main()
