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


def make(old, new):
    ops = []
    sm = difflib.SequenceMatcher(None, old, new, autojunk=False)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag != 'equal':
            ops.append([i1, i2 - i1, new[j1:j2].hex()])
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
