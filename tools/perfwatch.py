"""Passive performance watcher for Two Worlds: waits for TwoWorlds.exe, samples it while it is being played,
and keeps a short report up to date. Started (hidden) by tw-borderless.ps1 when tools\\perfwatch.on exists;
exits with the game. Read-only: it only suspends the main thread for a moment per sample.

usage: pythonw perfwatch.py [out_dir]      (default: mod\\out\\perf next to this repo)

out_dir\\latest.txt          short report, rewritten every 30 s of play (last 5 minutes + whole session)
out_dir\\hitches.log         one line per frame longer than 50 ms: when, how long, what the main thread was doing
out_dir\\sessions\\<start>.txt the final report of each session
"""
import collections
import ctypes
import ctypes.wintypes as wt
import os
import struct
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import profile_game as pg   # noqa: E402

SAMPLE_GAP = 0.002          # ~2 ms between samples (about 1-2% of the main thread)
HITCH_MS = 50.0
REPORT_EVERY = 30.0         # seconds of play
WINDOW = 300.0              # "recent" window, seconds of play


def find_pid():
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq TwoWorlds.exe', '/FO', 'CSV', '/NH'],
                         capture_output=True, text=True, creationflags=0x08000000).stdout
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if parts and parts[0].lower() == 'twoworlds.exe':
            return int(parts[1])
    return None


def alive(hp):
    code = wt.DWORD()
    return pg.k32.GetExitCodeProcess(hp, ctypes.byref(code)) and code.value == 259


def stats(frames):
    if not frames:
        return 'no frames'
    fs = sorted(frames)

    def q(x):
        return fs[min(len(fs) - 1, int(x * len(fs)))]
    return ('%.0f fps; frame ms median %.1f, 90%% %.1f, 99%% %.1f, worst %.0f; >33ms %d, >50ms %d, >100ms %d'
            % (1000.0 * len(fs) / max(sum(fs), 1), q(.5), q(.9), q(.99), fs[-1],
               sum(f > 33.4 for f in fs), sum(f > 50 for f in fs), sum(f > 100 for f in fs)))


def watch(out_dir):
    os.makedirs(os.path.join(out_dir, 'sessions'), exist_ok=True)
    pid = None
    while pid is None:
        pid = find_pid()
        if pid is None:
            time.sleep(2)
    time.sleep(5)
    hp = pg.k32.OpenProcess(pg.PROC_ACCESS | 0x1000, False, pid)     # + QUERY_LIMITED (exit code)
    mem = pg.Mem(hp)
    mods = None
    while mods is None and alive(hp):
        try:
            m = pg.modules(hp)
            if any(x[2].lower() == 'twoworlds.exe' for x in m) and any(x[2].lower() == 'ntdll.dll' for x in m):
                mods = m
        except Exception:
            pass
        time.sleep(1)
    if mods is None:
        return
    exe = next(m for m in mods if m[2].lower() == 'twoworlds.exe')
    nt = next(m for m in mods if m[2].lower() == 'ntdll.dll')
    code_lo, code_hi = exe[0] + 0x1000, exe[0] + 0x574000

    def modname(a):
        for lo, hi, nm in mods:
            if lo <= a < hi:
                return nm
        return '?'

    # main thread = the one that runs the frame (busiest over a few seconds of play)
    hs = {}
    for tid in pg.threads(pid):
        h = pg.k32.OpenThread(pg.THREAD_ACCESS, False, tid)
        if h:
            hs[tid] = h
    t0 = {t: pg.cpu_time(h) for t, h in hs.items()}
    time.sleep(3)
    main_tid = max(hs, key=lambda t: pg.cpu_time(hs[t]) - t0[t])
    h = hs[main_tid]

    start = time.strftime('%Y-%m-%d %H-%M-%S')
    hitch_log = open(os.path.join(out_dir, 'hitches.log'), 'a', buffering=1)
    hitch_log.write('--- session %s (pid %d)\n' % (start, pid))
    ctx = ctypes.create_string_buffer(pg.CTX_SIZE)
    recent = collections.deque()             # (play_time, frame_ms)
    session_frames = []
    state = collections.Counter()
    hitch_causes = collections.Counter()
    n_hitches = 0
    frame_samples = []
    in_present = False
    last_present = None
    played = 0.0
    cpu_played = 0
    next_report = REPORT_EVERY
    last = time.perf_counter()
    last_cpu = pg.cpu_time(h)
    u32 = pg.u32

    def report(final=False):
        lines = ['Two Worlds performance - session %s, %d min played%s'
                 % (start, played / 60, ' (ended)' if final else ''),
                 'updated %s; main thread used %.0f%% of one CPU core while playing'
                 % (time.strftime('%H:%M:%S'), 100.0 * cpu_played / 1e7 / max(played, 0.001)),
                 'last 5 min: ' + stats([f for _, f in recent]),
                 'session:    ' + stats(session_frames),
                 'main thread: ' + ', '.join('%s %.0f%%' % (k, 100.0 * v / max(sum(state.values()), 1))
                                             for k, v in state.most_common(6)),
                 'hitches (>%d ms): %d; main thread during them:' % (HITCH_MS, n_hitches)]
        tot = sum(hitch_causes.values()) or 1
        for w, k in hitch_causes.most_common(10):
            lines.append('  %5.1f%%  %s' % (100.0 * k / tot, w))
        text = '\n'.join(lines) + '\n'
        tmp = os.path.join(out_dir, 'latest.tmp')
        with open(tmp, 'w') as f:
            f.write(text)
        os.replace(tmp, os.path.join(out_dir, 'latest.txt'))
        if final:
            with open(os.path.join(out_dir, 'sessions', start + '.txt'), 'w') as f:
                f.write(text)

    report()
    while alive(hp):
        now = time.perf_counter()
        c = pg.cpu_time(h)
        fpid = wt.DWORD()
        u32.GetWindowThreadProcessId(u32.GetForegroundWindow(), ctypes.byref(fpid))
        if fpid.value != pid:
            last, last_cpu = now, c
            last_present = None
            in_present = False
            time.sleep(0.1)
            continue
        played += now - last
        cpu_played += c - last_cpu
        last, last_cpu = now, c
        if pg.k32.Wow64SuspendThread(h) == 0xFFFFFFFF:
            break
        struct.pack_into('<I', ctx, 0, pg.CTX_FLAGS)
        ok = pg.k32.Wow64GetThreadContext(h, ctx)
        stack = mem.read(struct.unpack_from('<I', ctx, pg.OFF_ESP)[0], 2048) if ok else b''
        pg.k32.ResumeThread(h)
        if not ok:
            time.sleep(SAMPLE_GAP)
            continue
        t = time.perf_counter()
        eip = struct.unpack_from('<I', ctx, pg.OFF_EIP)[0]
        mn = modname(eip)
        kind = pg.classify(mem, eip, nt)
        chain = []
        if not (exe[0] <= eip < exe[1]):
            for (v,) in struct.iter_unpack('<I', stack[:len(stack) & ~3]):
                if code_lo <= v < code_hi and pg.is_return_address(mem, v):
                    chain.append(v)
                    if len(chain) == 3:
                        break
        now_present = pg.PRESENT_RET in chain
        state['waiting for the screen (Present)' if now_present else
              {'sleep': 'sleeping', 'syscall': 'waiting', 'timer': 'timer'}.get(kind) or
              ('game code' if mn.lower() == 'twoworlds.exe' else mn)] += 1
        if now_present and not in_present:
            if last_present is not None:
                ft = (t - last_present) * 1000
                if ft < 5000:
                    recent.append((played, ft))
                    session_frames.append(ft)
                    if ft > HITCH_MS:
                        n_hitches += 1
                        what = collections.Counter(frame_samples)
                        hitch_causes.update(frame_samples)
                        hitch_log.write('%s  %4.0f ms  %s\n' % (
                            time.strftime('%H:%M:%S'), ft,
                            '; '.join('%s x%d' % (w, k) for w, k in what.most_common(3))))
            last_present = t
            frame_samples = []
        in_present = now_present
        if not now_present:
            if exe[0] <= eip < exe[1]:
                frame_samples.append('game code %08x' % (eip & ~0xFF))
            else:
                frame_samples.append('%s%s' % (mn, (' <- %08x' % chain[0]) if chain else ''))
        while recent and recent[0][0] < played - WINDOW:
            recent.popleft()
        if played >= next_report:
            next_report = played + REPORT_EVERY
            report()
        time.sleep(SAMPLE_GAP)
    report(final=True)
    hitch_log.close()
    for x in hs.values():
        pg.k32.CloseHandle(x)
    pg.k32.CloseHandle(hp)


def main():
    here = os.path.dirname(os.path.abspath(__file__))
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(here), 'mod', 'out', 'perf')
    os.makedirs(out_dir, exist_ok=True)
    import msvcrt
    lock = open(os.path.join(out_dir, 'perfwatch.lock'), 'w')
    try:
        msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)      # one watcher at a time
    except OSError:
        return
    try:
        watch(out_dir)
    except Exception as ex:          # never bother the game; leave a note
        os.makedirs(out_dir, exist_ok=True)
        with open(os.path.join(out_dir, 'perfwatch-error.txt'), 'a') as f:
            f.write('%s  %r\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), ex))


if __name__ == '__main__':
    main()
