"""Merge a user's TWRespawn.ini into a newer default: the result is the new default file (all its
comments and new keys) with every value the user had set kept. Keys the new default no longer has
are kept at the end.

usage: python inimerge.py <new_default.ini> <user.ini> <out.ini>
"""
import re
import sys

KEY = re.compile(r'^(\s*)([A-Za-z0-9_]+)(\s*=\s*)([^;#\r\n]*?)(\s*(?:[;#].*)?)$')


def values(lines):
    out = {}
    for line in lines:
        m = KEY.match(line)
        if m:
            out[m.group(2).lower()] = (m.group(2), m.group(4))
    return out


def main():
    new_path, user_path, out_path = sys.argv[1:4]
    with open(new_path, encoding='latin-1') as f:
        new_lines = f.read().splitlines()
    with open(user_path, encoding='latin-1') as f:
        user = values(f.read().splitlines())
    seen = set()
    out = []
    kept = 0
    for line in new_lines:
        m = KEY.match(line)
        if m and m.group(2).lower() in user:
            k = m.group(2).lower()
            seen.add(k)
            if user[k][1] != m.group(4):
                kept += 1
                print(f'  keeping your {m.group(2)} = {user[k][1]} (default {m.group(4)})')
            line = m.group(1) + m.group(2) + m.group(3) + user[k][1] + m.group(5)
        out.append(line)
    extra = [v for k, v in user.items() if k not in seen]
    if extra:
        out += ['', '; Kept from your previous settings file (no longer used by this version):']
        out += [f'{name} = {val}' for name, val in extra]
    with open(out_path, 'w', encoding='latin-1', newline='\r\n') as f:
        f.write('\n'.join(out) + '\n')
    print(f'merged settings: {kept} of your changed values kept, {len(extra)} old keys carried over -> {out_path}')


if __name__ == '__main__':
    main()
