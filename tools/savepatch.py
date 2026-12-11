"""Two Worlds 1 savegame script patcher (format per TW1_SavegamePatcher FORMAT.md).

  python savepatch.py <tools_dir> info  <save> <stock.wd> [<mod.wd>]
  python savepatch.py <tools_dir> patch <save> <out_save> <stock.wd> <mod.wd> [<guid-history.txt>]

A save embeds each running script as [prefix 5*u32][GUID][ECO image][u32 counter][u32 state]
[u32 0x20000][globals...]. Patching swaps GUID + ECO image of the scripts the mod ships, keeping
the globals - only allowed when the variable block size (ECO header word at +8) is unchanged.
Scripts are matched by GUID: the stock one (from stock.wd), the current mod one, or any GUID
listed in guid-history.txt (lines "<script path> <guid hex>") from earlier builds of the mod.
"""
import struct
import sys
import zlib

sys.path.insert(0, sys.argv[1])
from wdlib import Wd  # noqa: E402

TAIL_CONST = 0x20000


def eco_body(raw):
    if raw[:4] == b'ECO\x00':
        return raw
    rest, last = raw, None
    while rest:
        d = zlib.decompressobj()
        last = d.decompress(rest)
        rest = d.unused_data
    return last


def load_save(path):
    data = open(path, 'rb').read()
    if data[:4] != b'RGMH':
        raise SystemExit('not a Two Worlds save: ' + path)
    # the zlib stream is the tail of the file, preceded by its u32 length
    for pos in range(0x2028, len(data) - 6):
        if data[pos + 4:pos + 6] == b'\x78\x9c':
            n = struct.unpack_from('<I', data, pos)[0]
            if pos + 4 + n == len(data):
                payload = zlib.decompress(data[pos + 4:])
                return data[:pos], payload
    raise SystemExit('compressed payload not found in ' + path)


def scripts_in_wd(wd):
    """{lower path: (path, guid bytes, eco body)} for the .eco entries of an archive."""
    out = {}
    for key, (name, flags, off, clen, rlen, meta) in wd.entries.items():
        if not key.endswith('.eco') or not (flags & 0x20):
            continue
        guid = bytes.fromhex(meta['guid']) if isinstance(meta, dict) and meta.get('guid') else None
        if guid is None:
            continue
        out[key] = (name, guid, eco_body(wd.read(key)))
    return out


def find_records(payload):
    """Offsets of embedded script records: prefix [1, varsize, heap, 0x11, x] + GUID + 'ECO\\0'."""
    recs = []
    i = payload.find(b'ECO\x00')
    while i != -1:
        p = i - 16 - 20
        if p >= 0:
            one, vs, _heap, cls, _x = struct.unpack_from('<5I', payload, p)
            if one == 1 and cls == 0x11 and struct.unpack_from('<I', payload, i + 8)[0] == vs:
                recs.append((p, vs, payload[p + 20:p + 36]))
        i = payload.find(b'ECO\x00', i + 4)
    return recs


def image_end(payload, start):
    """End of the ECO image starting at `start`: first spot followed by u32<1000, u32<16, u32==0x20000."""
    j = start + 16
    while j + 12 <= len(payload):
        a, b, c = struct.unpack_from('<3I', payload, j)
        if c == TAIL_CONST and a < 1000 and b < 16:
            return j
        j += 1
    raise ValueError('end of script image not found')


def main():
    cmd = sys.argv[2]
    save = sys.argv[3]
    if cmd == 'info':
        stock_wd, mod_wd = sys.argv[4], (sys.argv[5] if len(sys.argv) > 5 else None)
    else:
        out_save, stock_wd, mod_wd = sys.argv[4], sys.argv[5], sys.argv[6]
    hist = sys.argv[7] if cmd == 'patch' and len(sys.argv) > 7 else None

    stock = scripts_in_wd(Wd(stock_wd))
    mod = scripts_in_wd(Wd(mod_wd)) if mod_wd else {}
    known = {}  # guid -> (label, path key)
    for k, (name, g, _) in stock.items():
        known[g] = ('stock', k)
    for k, (name, g, _) in mod.items():
        known[g] = ('mod (current)', k)
    if hist:
        try:
            for line in open(hist, encoding='utf-8'):
                parts = line.split()
                if len(parts) == 2:
                    known.setdefault(bytes.fromhex(parts[1]), ('mod (older build)', parts[0].lower()))
        except FileNotFoundError:
            pass

    head, payload = load_save(save)
    recs = find_records(payload)
    print(f'{save}: payload {len(payload)} bytes, {len(recs)} script records')
    plan = []
    for p, vs, g in recs:
        label, key = known.get(g, ('unknown', '?'))
        short = key.split('\\')[-1] if key != '?' else g.hex()
        print(f'  {short:32s} vars {vs:5d}  {label}')
        if cmd == 'patch' and key in mod and label != 'mod (current)':
            mname, mguid, mbody = mod[key]
            mvs = struct.unpack_from('<I', mbody, 8)[0]
            if mvs != vs:
                print(f'    SKIP: variable block {vs} in save vs {mvs} in mod')
                continue
            plan.append((p, short, mguid, mbody))

    if cmd != 'patch':
        return
    if not plan:
        print('nothing to patch')
        return
    for p, short, mguid, mbody in sorted(plan, reverse=True):
        img = p + 36
        end = image_end(payload, img)
        payload = payload[:p + 20] + mguid + mbody + payload[end:]
        print(f'  patched {short} ({end - img} -> {len(mbody)} bytes)')

    # verify: same record count, patched GUIDs present, each record still followed by its tail
    recs2 = find_records(payload)
    assert len(recs2) == len(recs), 'record count changed'
    for _, _, mguid, _ in plan:
        assert any(g == mguid for _, _, g in recs2), 'patched GUID missing'
    for p, _, _ in recs2:
        image_end(payload, p + 36)

    comp = zlib.compress(payload, 6)
    with open(out_save, 'wb') as f:
        f.write(head)
        f.write(struct.pack('<I', len(comp)))
        f.write(comp)
    head2, payload2 = load_save(out_save)
    assert payload2 == payload and head2 == head
    print(f'wrote {out_save} ({len(head) + 4 + len(comp)} bytes) and read it back OK')


main()
