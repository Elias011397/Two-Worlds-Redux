"""Pack compiled .eco scripts into a Two Worlds 1 mod archive (.wd).

usage: python wdpack.py <tools_dir> <reference.wd> <out.wd> <inner_path>=<compiled.eco> [...]

Each script keeps the resource name and class id of the same path in <reference.wd> and gets a NEW
GUID: the engine keys scripts by GUID, so a modded script under the original GUID is silently ignored
(TW1_SavegamePatcher FORMAT.md, section 4).
"""
import os
import struct
import sys
import time
import uuid
import zlib

sys.path.insert(0, sys.argv[1])
from wdlib import Wd  # noqa: E402

ref = Wd(sys.argv[2])
out_path = sys.argv[3]
items = [a.split('=', 1) for a in sys.argv[4:]]


def eco_body(raw):
    """The compiler writes [zlib header stream][zlib body stream]; the archive stores the body."""
    if raw[:4] == b'ECO\x00':
        return raw
    parts, rest = [], raw
    while rest:
        do = zlib.decompressobj()
        parts.append(do.decompress(rest))
        rest = do.unused_data
        if not do.eof:
            break
    body = parts[-1]
    assert body[:4] == b'ECO\x00', 'not an EarthC body'
    return body


data = bytearray()
archive_guid = uuid.uuid4().bytes
data += zlib.compress(b'\xff\xa1\xd0\x31WD\x00\x02' + archive_guid)
dir_entries = []
for inner, path in items:
    name, flags, _o, _c, _r, meta = ref.entries[inner.lower()]
    with open(path, 'rb') as f:
        body = eco_body(f.read())
    blob = zlib.compress(body, 9)
    off = len(data)
    data += blob
    guid = uuid.uuid4().bytes
    e = bytes([len(name)]) + name.encode('latin-1')
    fl = 0x01 | 0x02 | 0x20 | (0x08 if 'name' in meta else 0) | (0x10 if 'num' in meta else 0)
    e += struct.pack('<BIII', fl, off, len(blob), len(body))
    if 'name' in meta:
        e += bytes([len(meta['name'])]) + meta['name'].encode('latin-1')
    if 'num' in meta:
        e += struct.pack('<I', meta['num'])
    e += guid
    dir_entries.append(e)
    print(f'{name}: {len(body)} bytes, flags {fl:#x}, name={meta.get("name")!r}, class={meta.get("num")}, '
          f'new guid {guid.hex()}')

filetime = int((time.time() + 11644473600) * 10_000_000)
table = struct.pack('<QH', filetime, len(dir_entries)) + b''.join(dir_entries)
ctable = zlib.compress(table, 9)
data += ctable + struct.pack('<I', len(ctable) + 4)
with open(out_path, 'wb') as f:
    f.write(data)

# read it back with the same reader the checks use
chk = Wd(out_path)
for inner, path in items:
    with open(path, 'rb') as f:
        assert chk.read(inner) == eco_body(f.read())
print(f'wrote {out_path} ({len(data)} bytes, {len(items)} scripts) and read it back OK')
