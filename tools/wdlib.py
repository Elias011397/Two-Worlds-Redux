"""Minimal reader for Two Worlds 1 .wd archives (format as documented by TW1_EcoTool / WD Repacker)."""
import struct
import zlib


class Wd:
    def __init__(self, path):
        self.path = path
        self.entries = {}
        self.order = []
        with open(path, 'rb') as f:
            f.seek(-4, 2)
            size = f.tell() + 4
            dir_len = struct.unpack('<I', f.read(4))[0]
            f.seek(size - dir_len)
            table = zlib.decompressobj().decompress(f.read(dir_len))
        off = 8
        count = struct.unpack_from('<H', table, off)[0]
        off += 2
        for _ in range(count):
            nlen = table[off]
            off += 1
            name = table[off:off + nlen].decode('latin-1')
            off += nlen
            flags, foff, clen, rlen = struct.unpack_from('<BIII', table, off)
            off += 13
            meta = {}
            if flags & 0x08:
                meta['name'] = table[off + 1:off + 1 + table[off]].decode('latin-1')
                off += 1 + table[off]
            if flags & 0x10:
                meta['num'] = struct.unpack_from('<I', table, off)[0]
                off += 4
            if flags & 0x20:
                meta['guid'] = table[off:off + 16].hex()
                off += 16
            self.entries[name.lower()] = (name, flags, foff, clen, rlen, meta)
            self.order.append(name)

    def read(self, name):
        n, flags, foff, clen, rlen, meta = self.entries[name.lower()]
        with open(self.path, 'rb') as f:
            f.seek(foff)
            blob = f.read(clen)
        if flags & 0x01:
            return zlib.decompressobj().decompress(blob)
        return blob
