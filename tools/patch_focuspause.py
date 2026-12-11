"""Pause Two Worlds (single player) while its window is not in front, and unpause when it comes back.

usage: python patch_focuspause.py apply|remove|check <TwoWorlds.exe>

The main loop (frame function 0x404e40) already tests GetForegroundWindow() each frame and stores the result
in [0xa74e6c] (it only uses it to skip drawing). Unfocused, the world simulation kept running unseen, which
is why a fight could happen while the game was in the background. This hooks the store of that flag:

  focus lost   -> if single player ([0xa8fd70] == 0) and not already paused ([0xa8fd28] == 0):
                  call the game's own SetPause(1) (0x40ff70, eax = on/off; the Pause key uses it via 0x43767a)
                  and remember it in [AUTO]. Also Sleep(20) per frame while unfocused (no 100% CPU spin).
  focus back   -> if we paused it ([AUTO] != 0) and it is still paused: SetPause(0). A pause the player set
                  with the Pause key before leaving is left alone.

Code goes in the zero bytes after the ITW input patch at the end of .text (0x974960, inside the section's
raw data, executable). AUTO is a dword in the zero-filled tail of the last .data page (0xb64ff0, past the
section's virtual size 0x13d958, never referenced by the game).
"""
import struct
import sys

TEXT_VA, TEXT_RAW = 0x401000, 0x400

HOOK = 0x404e54
HOOK_ORIG = bytes.fromhex('833d70fda80000' '890d6c4ea700')      # cmp [a8fd70],0 ; mov [a74e6c],ecx
BACK = 0x404e61                                                 # jne 0x404e68 (uses the cmp's flags)
CAVE = 0x974960
CAVE_MAX = 0x974a00 - CAVE
AUTO = 0xb64ff0
NETGAME, PAUSED, FOCUS = 0xa8fd70, 0xa8fd28, 0xa74e6c
SETPAUSE, SLEEP_IAT = 0x40ff70, 0x97517c


def off(va):
    return va - TEXT_VA + TEXT_RAW


def d(v):
    return struct.pack('<I', v)


def build_cave():
    code = bytearray()
    fix = []                                    # (pos of rel8, label)
    labels = {}

    def emit(b):
        code.extend(b)

    def jcc8(op, label):
        emit(bytes([op, 0]))
        fix.append((len(code) - 1, label))

    def rel32(op, target):
        emit(bytes([op]) + struct.pack('<i', target - (CAVE + len(code) + 5)))

    emit(b'\x89\x0d' + d(FOCUS))                        # mov [focus], ecx
    emit(b'\x83\x3d' + d(NETGAME) + b'\x00')            # cmp dword [netgame], 0
    jcc8(0x75, 'done')                                  # jne done
    emit(b'\x85\xc9')                                   # test ecx, ecx
    jcc8(0x75, 'focused')                               # jnz focused
    emit(b'\x6a\x14' + b'\xff\x15' + d(SLEEP_IAT))      # Sleep(20)
    emit(b'\x83\x3d' + d(AUTO) + b'\x00')               # cmp dword [auto], 0
    jcc8(0x75, 'done')
    emit(b'\x83\x3d' + d(PAUSED) + b'\x00')             # cmp dword [paused], 0
    jcc8(0x75, 'done')                                  # player already paused: leave it
    emit(b'\xb8' + d(1))                                # mov eax, 1
    emit(b'\xa3' + d(AUTO))                             # mov [auto], eax
    rel32(0xe8, SETPAUSE)                               # SetPause(1)
    jcc8(0xeb, 'done')
    labels['focused'] = len(code)
    emit(b'\x83\x3d' + d(AUTO) + b'\x00')               # cmp dword [auto], 0
    jcc8(0x74, 'done')
    emit(b'\xc7\x05' + d(AUTO) + d(0))                  # mov dword [auto], 0
    emit(b'\x83\x3d' + d(PAUSED) + b'\x00')             # cmp dword [paused], 0
    jcc8(0x74, 'done')                                  # player unpaused meanwhile
    emit(b'\x31\xc0')                                   # xor eax, eax
    rel32(0xe8, SETPAUSE)                               # SetPause(0)
    labels['done'] = len(code)
    emit(b'\x83\x3d' + d(NETGAME) + b'\x00')            # cmp dword [netgame], 0  (flags for the jne at BACK)
    rel32(0xe9, BACK)                                   # jmp back
    for pos, label in fix:
        rel = labels[label] - (pos + 1)
        assert -128 <= rel <= 127
        code[pos] = rel & 0xff
    assert len(code) <= CAVE_MAX
    return bytes(code)


def hook_bytes():
    return b'\xe9' + struct.pack('<i', CAVE - (HOOK + 5)) + b'\x90' * (len(HOOK_ORIG) - 5)


def main():
    mode, path = sys.argv[1], sys.argv[2]
    exe = bytearray(open(path, 'rb').read())
    cave = build_cave()
    h = exe[off(HOOK):off(HOOK) + len(HOOK_ORIG)]
    c = exe[off(CAVE):off(CAVE) + len(cave)]
    applied = h == hook_bytes() and c == cave
    clean = h == HOOK_ORIG and c == bytes(len(cave))
    if mode == 'check':
        print('applied' if applied else 'not applied' if clean else 'UNKNOWN bytes (other version/patch?)')
        return
    if mode == 'apply':
        if applied:
            print('already applied')
            return
        if not clean:
            sys.exit('unexpected bytes at hook or cave; nothing changed')
        exe[off(HOOK):off(HOOK) + len(HOOK_ORIG)] = hook_bytes()
        exe[off(CAVE):off(CAVE) + len(cave)] = cave
    elif mode == 'remove':
        if clean:
            print('not applied')
            return
        if not applied:
            sys.exit('unexpected bytes; nothing changed')
        exe[off(HOOK):off(HOOK) + len(HOOK_ORIG)] = HOOK_ORIG
        exe[off(CAVE):off(CAVE) + len(cave)] = bytes(len(cave))
    open(path, 'wb').write(exe)
    print(mode, 'done:', len(cave), 'cave bytes at', hex(CAVE))


if __name__ == '__main__':
    main()
