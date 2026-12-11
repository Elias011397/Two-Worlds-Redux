"""Read-only snapshot of every container object in a running TwoWorlds.exe, to find which field changes when a
container is opened for the first time (the engine's "was opened" flag behind the green/yellow eye).

usage: python memscan_containers.py snap <out.bin>         save all container objects (first 0x200 bytes each)
       python memscan_containers.py diff <a.bin> <b.bin>   print the bytes that changed per object

Containers are found by their C++ vtable pointer (CContainer, 0x9D7C7C in the Steam v1.7 exe). Only reads memory
(PROCESS_VM_READ | PROCESS_QUERY_INFORMATION); never writes to the game. Standard library only.
"""
import ctypes
import ctypes.wintypes as wt
import pickle
import struct
import subprocess
import sys

VTABLE = 0x9D7C7C
SIZE = 0x200

k32 = ctypes.WinDLL('kernel32', use_last_error=True)


class MBI(ctypes.Structure):
    _fields_ = [('BaseAddress', ctypes.c_void_p), ('AllocationBase', ctypes.c_void_p),
                ('AllocationProtect', wt.DWORD), ('PartitionId', wt.WORD), ('RegionSize', ctypes.c_size_t),
                ('State', wt.DWORD), ('Protect', wt.DWORD), ('Type', wt.DWORD)]


def game_pid():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq TwoWorlds.exe', '/FO', 'CSV', '/NH'],
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if parts and parts[0].lower() == 'twoworlds.exe':
            return int(parts[1])
    sys.exit('TwoWorlds.exe is not running')


def snap(path):
    pid = game_pid()
    h = k32.OpenProcess(0x0010 | 0x0400, False, pid)
    if not h:
        sys.exit(f'OpenProcess failed: {ctypes.get_last_error()}')
    k32.VirtualQueryEx.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.POINTER(MBI), ctypes.c_size_t]
    k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                      ctypes.POINTER(ctypes.c_size_t)]
    pat = struct.pack('<I', VTABLE)
    objs = {}
    addr = 0
    mbi = MBI()
    while addr < 0x100000000 and k32.VirtualQueryEx(h, addr, ctypes.byref(mbi), ctypes.sizeof(mbi)):
        base, size = mbi.BaseAddress or 0, mbi.RegionSize
        writable = mbi.Protect & 0xCC and not mbi.Protect & 0x100     # RW / WC / ERW / EWC, not guard
        if mbi.State == 0x1000 and writable and size < 0x10000000:
            buf = ctypes.create_string_buffer(size)
            got = ctypes.c_size_t()
            if k32.ReadProcessMemory(h, base, buf, size, ctypes.byref(got)):
                raw = buf.raw[:got.value]
                i = raw.find(pat)
                while i >= 0:
                    if i % 4 == 0 and i + SIZE <= len(raw):
                        objs[base + i] = raw[i:i + SIZE]
                    i = raw.find(pat, i + 4)
        addr = base + size
    k32.CloseHandle(h)
    with open(path, 'wb') as f:
        pickle.dump(objs, f)
    print(f'{len(objs)} container objects saved to {path}')


def diff(a, b):
    A = pickle.load(open(a, 'rb'))
    B = pickle.load(open(b, 'rb'))
    common = sorted(set(A) & set(B))
    print(f'{len(A)} / {len(B)} objects, {len(common)} in both')
    changed = 0
    for addr in common:
        x, y = A[addr], B[addr]
        if x == y:
            continue
        changed += 1
        diffs = [(o, x[o], y[o]) for o in range(SIZE) if x[o] != y[o]]
        print(f'object {addr:08x}: ' + ', '.join(f'+{o:03x} {p:02x}->{q:02x}' for o, p, q in diffs[:40]))
    print(f'{changed} objects changed')


if __name__ == '__main__':
    if sys.argv[1] == 'snap':
        snap(sys.argv[2])
    else:
        diff(sys.argv[2], sys.argv[3])
