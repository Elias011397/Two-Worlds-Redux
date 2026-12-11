"""Small byte patches between two versions of a file, for game files that may not be shared whole.

usage: python binpatch.py make  <original> <changed> <patch.json>
       python binpatch.py apply <original> <patch.json> <out>

The patch holds only the changed byte runs (with their position in the original) and SHA-256 hashes of both
versions: apply refuses an original that is not the one the patch was made from, and checks the result.
"""
import difflib
import hashlib
import json
import sys


def sha(b):
    return hashlib.sha256(b).hexdigest()


SMALL = 16384     # regions up to this size are diffed byte by byte; larger ones are split at a shared anchor
ANCHOR = 32


def _anchor(old, new, a0, a1, b0, b1):
    """A block found exactly once in old[a0:a1] and once in new[b0:b1], tried from the middle outwards."""
    mid = (a0 + a1) // 2
    step = max(ANCHOR, (a1 - a0) // 64)
    for k in range(64):
        for pos in (mid + k * step, mid - k * step):
            if a0 <= pos <= a1 - ANCHOR:
                blk = old[pos:pos + ANCHOR]
                if old.find(blk, a0, a1) != pos or old.find(blk, pos + 1, a1) >= 0:
                    continue
                j = new.find(blk, b0, b1)
                if j >= 0 and new.find(blk, j + 1, b1) < 0:
                    return pos, j
    return None


def _diff(old, new, a0, a1, b0, b1, ops):
    while a0 < a1 and b0 < b1 and old[a0] == new[b0]:
        a0 += 1
        b0 += 1
    while a1 > a0 and b1 > b0 and old[a1 - 1] == new[b1 - 1]:
        a1 -= 1
        b1 -= 1
    if a0 == a1 and b0 == b1:
        return
    if max(a1 - a0, b1 - b0) > SMALL:
        hit = _anchor(old, new, a0, a1, b0, b1)
        if hit:
            i, j = hit
            _diff(old, new, a0, i, b0, j, ops)
            _diff(old, new, i, a1, j, b1, ops)
            return
    sm = difflib.SequenceMatcher(None, old[a0:a1], new[b0:b1], autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != 'equal':
            ops.append([a0 + i1, i2 - i1, new[b0 + j1:b0 + j2].hex()])


def make(old, new):
    ops = []
    _diff(old, new, 0, len(old), 0, len(new), ops)
    return {'format': 'twr-binpatch-1', 'old_sha256': sha(old), 'old_size': len(old),
            'new_sha256': sha(new), 'new_size': len(new), 'ops': ops}


def apply(old, patch):
    if sha(old) != patch['old_sha256']:
        raise ValueError('original does not match the patch (other game version or already changed?)')
    out, pos = bytearray(), 0
    for start, length, data in patch['ops']:
        out += old[pos:start]
        out += bytes.fromhex(data)
        pos = start + length
    out += old[pos:]
    if sha(bytes(out)) != patch['new_sha256']:
        raise ValueError('patched result has the wrong hash')
    return bytes(out)


def main():
    mode = sys.argv[1]
    if mode == 'make':
        old, new = open(sys.argv[2], 'rb').read(), open(sys.argv[3], 'rb').read()
        p = make(old, new)
        with open(sys.argv[4], 'w') as f:
            json.dump(p, f, indent=0)
        print('%d changed runs, %d bytes of new data' % (len(p['ops']), sum(len(o[2]) // 2 for o in p['ops'])))
        assert apply(old, p) == new
    elif mode == 'apply':
        old = open(sys.argv[2], 'rb').read()
        with open(sys.argv[3]) as f:
            p = json.load(f)
        open(sys.argv[4], 'wb').write(apply(old, p))
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
