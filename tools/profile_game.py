"""Sampling profiler for a running TwoWorlds.exe (32-bit), standard library only (capstone not needed).

usage: python profile_game.py [seconds=30] [out.txt]

Start it, switch to the game and play somewhere choppy. Samples are only taken while the game window is in
front, until <seconds> of play are collected (gives up after 5 minutes). Every ~1 ms it suspends the game's
busiest thread for a moment, reads where it is, and resumes it. Nothing in the game is written.

Report:
  - how much of one CPU core the main thread used while playing
  - main thread state: sleeping (Sleep/NtDelayExecution), waiting (other system calls), polling the
    high-resolution timer (QueryPerformanceCounter), or running code
  - for sleeping, waiting and timer polling: the game code that called it (return addresses checked against
    the call instruction before them, so stale stack values are skipped)
  - the hottest TwoWorlds.exe code (256-byte buckets)
"""
import collections
import ctypes
import ctypes.wintypes as wt
import struct
import subprocess
import sys
import time

k32 = ctypes.WinDLL('kernel32', use_last_error=True)
psapi = ctypes.WinDLL('psapi', use_last_error=True)
u32 = ctypes.WinDLL('user32')

THREAD_ACCESS = 0x0002 | 0x0008 | 0x0040        # SUSPEND_RESUME | GET_CONTEXT | QUERY_INFORMATION
PROC_ACCESS = 0x0010 | 0x0400                   # VM_READ | QUERY_INFORMATION
CTX_FLAGS = 0x00010003                          # WOW64_CONTEXT_CONTROL | INTEGER
CTX_SIZE = 716
OFF_EIP, OFF_ESP = 0xB8, 0xC4
PRESENT_RET = 0x7eadc4      # return address of the game's IDirect3DDevice9::Present call (Steam v1.7 exe)

k32.Wow64GetThreadContext.argtypes = [wt.HANDLE, ctypes.c_void_p]
k32.Wow64SuspendThread.argtypes = [wt.HANDLE]
k32.ResumeThread.argtypes = [wt.HANDLE]
k32.OpenThread.restype = wt.HANDLE
k32.OpenProcess.restype = wt.HANDLE
k32.ReadProcessMemory.argtypes = [wt.HANDLE, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_size_t,
                                  ctypes.POINTER(ctypes.c_size_t)]
k32.GetThreadTimes.argtypes = [wt.HANDLE] + [ctypes.POINTER(ctypes.c_ulonglong)] * 4
k32.CreateToolhelp32Snapshot.restype = wt.HANDLE
u32.GetForegroundWindow.restype = wt.HWND


class THREADENTRY32(ctypes.Structure):
    _fields_ = [('dwSize', wt.DWORD), ('cntUsage', wt.DWORD), ('th32ThreadID', wt.DWORD),
                ('th32OwnerProcessID', wt.DWORD), ('tpBasePri', ctypes.c_long), ('tpDeltaPri', ctypes.c_long),
                ('dwFlags', wt.DWORD)]


class MODULEINFO(ctypes.Structure):
    _fields_ = [('lpBaseOfDll', ctypes.c_void_p), ('SizeOfImage', wt.DWORD), ('EntryPoint', ctypes.c_void_p)]


def game_pid():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq TwoWorlds.exe', '/FO', 'CSV', '/NH'],
                         capture_output=True, text=True).stdout
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if parts and parts[0].lower() == 'twoworlds.exe':
            return int(parts[1])
    sys.exit('TwoWorlds.exe is not running')


def threads(pid):
    snap = k32.CreateToolhelp32Snapshot(0x4, 0)
    te = THREADENTRY32()
    te.dwSize = ctypes.sizeof(te)
    ids = []
    ok = k32.Thread32First(snap, ctypes.byref(te))
    while ok:
        if te.th32OwnerProcessID == pid:
            ids.append(te.th32ThreadID)
        ok = k32.Thread32Next(snap, ctypes.byref(te))
    k32.CloseHandle(snap)
    return ids


def modules(hp):
    arr = (ctypes.c_void_p * 1024)()
    need = wt.DWORD()
    psapi.EnumProcessModulesEx(hp, arr, ctypes.sizeof(arr), ctypes.byref(need), 1)   # LIST_MODULES_32BIT
    mods = []
    for i in range(need.value // ctypes.sizeof(ctypes.c_void_p)):
        name = ctypes.create_unicode_buffer(260)
        psapi.GetModuleBaseNameW(hp, ctypes.c_void_p(arr[i]), name, 260)
        mi = MODULEINFO()
        psapi.GetModuleInformation(hp, ctypes.c_void_p(arr[i]), ctypes.byref(mi), ctypes.sizeof(mi))
        mods.append(((mi.lpBaseOfDll or 0), (mi.lpBaseOfDll or 0) + mi.SizeOfImage, name.value))
    return sorted(mods)


def cpu_time(h):
    c, e, k, u = (ctypes.c_ulonglong() for _ in range(4))
    k32.GetThreadTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u))
    return k.value + u.value


class Mem:
    def __init__(self, hp):
        self.hp = hp
        self.cache = {}

    def read(self, addr, n):
        buf = ctypes.create_string_buffer(n)
        got = ctypes.c_size_t()
        if k32.ReadProcessMemory(self.hp, ctypes.c_void_p(addr), buf, n, ctypes.byref(got)):
            return buf.raw[:got.value]
        return b''

    def bytes_before(self, addr, n):
        out = bytearray()
        for a in range(addr - n, addr):
            p = a & ~0xFFF
            if p not in self.cache:                 # code pages only: they do not change
                self.cache[p] = self.read(p, 0x1000)
            pg = self.cache[p]
            o = a & 0xFFF
            out.append(pg[o] if o < len(pg) else 0)
        return bytes(out)


def is_return_address(mem, v):
    """True if the bytes before v are a call instruction (so v is a real return address)."""
    b = mem.bytes_before(v, 7)
    if len(b) < 7:
        return False
    if b[2] == 0xE8:                                                        # call rel32
        return True
    if b[1] == 0xFF and (b[2] & 0x38) == 0x10 and (b[2] >> 6) in (0, 2):     # call [disp32] / [reg+disp32]
        return True
    if b[5] == 0xFF and 0xD0 <= b[6] <= 0xD7:                               # call reg
        return True
    if b[4] == 0xFF and (b[5] & 0x38) == 0x10 and (b[5] >> 6) == 1:          # call [reg+disp8]
        return True
    if b[5] == 0xFF and (b[6] & 0x38) == 0x10 and (b[6] >> 6) == 0:          # call [reg]
        return True
    return False


def classify(mem, eip, nt):
    """'sleep' / 'syscall' / 'timer' / None for an instruction pointer in 32-bit ntdll."""
    if not (nt[0] <= eip < nt[1]):
        return None
    b = mem.bytes_before(eip, 12)
    # system call stub: mov eax, imm32 ; mov edx, imm32 ; call edx   <- eip
    if b[0] == 0xB8 and b[5] == 0xBA and b[10] == 0xFF and b[11] == 0xD2:
        num = struct.unpack_from('<I', b, 1)[0] & 0xFFF
        return 'sleep' if num == 0x34 else 'syscall'
    if b'\x0f\x01\xf9' in b or b'\x0f\x31' in b:                            # rdtscp / rdtsc (QPC)
        return 'timer'
    return None


def main():
    want = float(sys.argv[1]) if len(sys.argv) > 1 else 30.0
    out = sys.argv[2] if len(sys.argv) > 2 else None
    pid = game_pid()
    hp = k32.OpenProcess(PROC_ACCESS, False, pid)
    mem = Mem(hp)
    mods = modules(hp)
    exe = next(m for m in mods if m[2].lower() == 'twoworlds.exe')
    nt = next(m for m in mods if m[2].lower() == 'ntdll.dll')
    code_lo, code_hi = exe[0] + 0x1000, exe[0] + 0x574000

    def modname(a):
        for lo, hi, nm in mods:
            if lo <= a < hi:
                return nm
        return '?'

    hs = {}
    for tid in threads(pid):
        h = k32.OpenThread(THREAD_ACCESS, False, tid)
        if h:
            hs[tid] = h
    t0 = {tid: cpu_time(h) for tid, h in hs.items()}
    time.sleep(0.5)
    main_tid = max(hs, key=lambda t: cpu_time(hs[t]) - t0[t])
    h = hs[main_tid]
    print('main thread %d: switch to the game and play (samples only while it is in front)...' % main_tid,
          flush=True)

    ctx = ctypes.create_string_buffer(CTX_SIZE)
    by_module = collections.Counter()
    state = collections.Counter()
    callers = {'sleep': collections.Counter(), 'timer': collections.Counter(), 'syscall': collections.Counter()}
    exe_buckets = collections.Counter()
    frames = []                       # frame times, ms (from one Present to the next)
    frame_samples = []                # what the main thread did outside Present in the current frame
    slow_what = collections.Counter()
    slow_frames = 0
    in_present = False
    last_present = None
    n = 0
    played = 0.0
    cpu_played = 0
    give_up = time.perf_counter() + 300
    last = time.perf_counter()
    last_cpu = cpu_time(h)
    while played < want and time.perf_counter() < give_up:
        now = time.perf_counter()
        c = cpu_time(h)
        fpid = wt.DWORD()
        u32.GetWindowThreadProcessId(u32.GetForegroundWindow(), ctypes.byref(fpid))
        if fpid.value != pid:
            last, last_cpu = now, c
            time.sleep(0.05)
            continue
        played += now - last
        cpu_played += c - last_cpu
        last, last_cpu = now, c
        if k32.Wow64SuspendThread(h) == 0xFFFFFFFF:
            break
        struct.pack_into('<I', ctx, 0, CTX_FLAGS)
        ok = k32.Wow64GetThreadContext(h, ctx)
        stack = b''
        if ok:
            stack = mem.read(struct.unpack_from('<I', ctx, OFF_ESP)[0], 4096)
        k32.ResumeThread(h)
        if not ok:
            continue
        n += 1
        t_sample = time.perf_counter()
        eip = struct.unpack_from('<I', ctx, OFF_EIP)[0]
        mn = modname(eip)
        chain = []
        if not (exe[0] <= eip < exe[1]):
            for (v,) in struct.iter_unpack('<I', stack[:len(stack) & ~3]):
                if code_lo <= v < code_hi and is_return_address(mem, v):
                    chain.append(v)
                    if len(chain) == 3:
                        break
        now_present = PRESENT_RET in chain
        if now_present and not in_present:
            if last_present is not None and t_sample - last_present < 2.0:
                ft = (t_sample - last_present) * 1000
                frames.append(ft)
                if ft > 33.4:
                    slow_frames += 1
                    slow_what.update(frame_samples)
            last_present = t_sample
            frame_samples = []
        in_present = now_present
        if not now_present:
            if exe[0] <= eip < exe[1]:
                frame_samples.append('game code %08x' % (eip & ~0xFF))
            else:
                frame_samples.append('%s <- %s' % (mn, chain[0] and '%08x' % chain[0] if chain else '?'))
        by_module[mn] += 1
        kind = classify(mem, eip, nt)
        state[kind or ('running game code' if mn.lower() == 'twoworlds.exe' else 'running in ' + mn)] += 1
        if exe[0] <= eip < exe[1]:
            exe_buckets[eip & ~0xFF] += 1
        elif kind:
            callers[kind][' <- '.join('%08x' % v for v in chain) or '?'] += 1
        time.sleep(0.001)

    names = {'sleep': 'sleeping (Sleep)', 'syscall': 'waiting in another system call',
             'timer': 'reading the timer (QueryPerformanceCounter)'}
    lines = ['%d samples over %.0f s of play; the main thread used %.0f%% of one CPU core while playing'
             % (n, played, 100.0 * cpu_played / 1e7 / max(played, 0.001)), '', 'main thread state:']
    for k, v in state.most_common(12):
        lines.append('  %5.1f%%  %s' % (100.0 * v / max(n, 1), names.get(k, k)))
    lines += ['', 'main thread by module: ' + ', '.join('%s %.0f%%' % (m, 100.0 * v / max(n, 1))
                                                         for m, v in by_module.most_common(8))]
    for kind, title in (('sleep', 'who calls Sleep'), ('timer', 'who reads the timer'),
                        ('syscall', 'who waits in other system calls')):
        lines += ['', title + ' (return addresses in TwoWorlds.exe, innermost first):']
        for s, v in callers[kind].most_common(8):
            lines.append('  %5.1f%%  %s' % (100.0 * v / max(n, 1), s))
    if frames:
        fs = sorted(frames)

        def pct(q):
            return fs[min(len(fs) - 1, int(q * len(fs)))]
        lines += ['', 'frames: %d (%.0f fps average); frame time ms: median %.1f, 90%% %.1f, 99%% %.1f, worst %.1f'
                  % (len(fs), 1000.0 * len(fs) / max(sum(fs), 1), pct(.5), pct(.9), pct(.99), fs[-1]),
                  '  frames over 33 ms: %d, over 50 ms: %d, over 100 ms: %d'
                  % (sum(f > 33.4 for f in fs), sum(f > 50 for f in fs), sum(f > 100 for f in fs))]
        if slow_frames:
            tot_s = sum(slow_what.values()) or 1
            lines.append('  in those slow frames the main thread was busy with (outside Present):')
            for w, k in slow_what.most_common(15):
                lines.append('    %5.1f%%  %s' % (100.0 * k / tot_s, w))
    tot = sum(exe_buckets.values()) or 1
    lines += ['', 'hottest TwoWorlds.exe code (256-byte buckets, % of game-code samples):']
    for b, k in exe_buckets.most_common(25):
        lines.append('  %08x  %5.1f%%' % (b, 100.0 * k / tot))
    text = '\n'.join(lines)
    print(text)
    if out:
        open(out, 'w').write(text + '\n')
    for x in hs.values():
        k32.CloseHandle(x)
    k32.CloseHandle(hp)


if __name__ == '__main__':
    main()
