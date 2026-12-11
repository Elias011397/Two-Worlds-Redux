"""Set the large-address-aware flag on TwoWorlds.exe (what the community "4GB patch" does): the 32-bit game may
then use up to 4 GB of memory on 64-bit Windows instead of 2 GB.

usage: python patch_laa.py apply|remove|check <TwoWorlds.exe>

Sets IMAGE_FILE_LARGE_ADDRESS_AWARE (0x20) in the PE file header and recomputes the PE checksum, exactly as the
4GB patch tool does (byte-identical result).
"""
import struct
import sys

LAA = 0x20


def pe_checksum(data, csum_off):
    s = 0
    n = len(data) & ~1
    for i in range(0, n, 2):
        if i == csum_off or i == csum_off + 2:
            continue
        s += data[i] | (data[i + 1] << 8)
        s = (s & 0xFFFF) + (s >> 16)
    if len(data) & 1:
        s += data[-1]
        s = (s & 0xFFFF) + (s >> 16)
    s = (s & 0xFFFF) + (s >> 16)
    return (s + len(data)) & 0xFFFFFFFF


def offsets(exe):
    pe = struct.unpack_from('<I', exe, 0x3C)[0]
    if exe[pe:pe + 4] != b'PE\0\0':
        raise ValueError('not a PE file')
    return pe + 22, pe + 24 + 64          # Characteristics, OptionalHeader.CheckSum


def set_flag(exe, on):
    chars, csum = offsets(exe)
    c = struct.unpack_from('<H', exe, chars)[0]
    struct.pack_into('<H', exe, chars, (c | LAA) if on else (c & ~LAA))
    struct.pack_into('<I', exe, csum, pe_checksum(exe, csum))


def is_set(exe):
    chars, _ = offsets(exe)
    return bool(struct.unpack_from('<H', exe, chars)[0] & LAA)


def main():
    mode, path = sys.argv[1], sys.argv[2]
    exe = bytearray(open(path, 'rb').read())
    if mode == 'check':
        print('applied' if is_set(exe) else 'not applied')
        return
    want = mode == 'apply'
    if is_set(exe) == want:
        print('already ' + ('applied' if want else 'removed'))
        return
    set_flag(exe, want)
    open(path, 'wb').write(exe)
    print(mode, 'done')


if __name__ == '__main__':
    main()
