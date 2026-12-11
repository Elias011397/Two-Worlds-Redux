"""Pack plain data files (no scripts) into a Two Worlds 1 mod archive (.wd).

usage: python wdpack_files.py <tools_dir> <out.wd> <inner_path>=<file> [...]

Entries are stored zlib-compressed with flags 0x01 and no extra metadata, as the game's own
archives store interface files (e.g. Interface\\Dialogs.rc in Update16.wd).
"""
import struct
import sys
import time
import uuid
import zlib

sys.path.insert(0, sys.argv[1])
from wdlib import Wd  # noqa: E402

out_path = sys.argv[2]
items = [a.split('=', 1) for a in sys.argv[3:]]

data = bytearray()
data += zlib.compress(b'\xff\xa1\xd0\x31WD\x00\x02' + uuid.uuid4().bytes)
dir_entries = []
for inner, path in items:
    with open(path, 'rb') as f:
        body = f.read()
    blob = zlib.compress(body, 9)
    off = len(data)
    data += blob
    e = bytes([len(inner)]) + inner.encode('latin-1') + struct.pack('<BIII', 0x01, off, len(blob), len(body))
    dir_entries.append(e)
    print(f'{inner}: {len(body)} bytes')

filetime = int((time.time() + 11644473600) * 10_000_000)
table = struct.pack('<QH', filetime, len(dir_entries)) + b''.join(dir_entries)
ctable = zlib.compress(table, 9)
data += ctable + struct.pack('<I', len(ctable) + 4)
with open(out_path, 'wb') as f:
    f.write(data)

chk = Wd(out_path)
for inner, path in items:
    with open(path, 'rb') as f:
        assert chk.read(inner) == f.read()
print(f'wrote {out_path} ({len(data)} bytes, {len(items)} files) and read it back OK')
