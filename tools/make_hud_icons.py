"""Build the HUD overlay's textures from the game's own spell card art.

usage: python make_hud_icons.py <WDFiles dir> <par file> <out dir>

  <out>/MAGIC_<NAME>.png   one per spell card: the card picture, full art width, cut to a circle (96x96, alpha)
  <out>/_RING.png          thin white ring (the HUD tints it and shows only the part that is left)
  <out>/_POTION.png        timed effects that are not spells (potions)
  <out>/_DEBUFF.png        harmful effects that are not spells (poison, stun, slow...)
  <out>/names.txt          MAGIC_<NAME>=Display name  (from the card id; the overlay shows these for summons)
The spell -> card texture link comes from the spell record (its card particle) and that particle's texture.
"""
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import dxt5      # noqa: E402
import parread   # noqa: E402
import wdlib     # noqa: E402

SIZE = 96
CX, CY, R = 64.0, 105.0, 53.0          # card art: x 11-117, y 14-212 inside the frame of a 128x256 card


def archives(wddir):
    # newest first: a name found in a later update wins
    return [wdlib.Wd(os.path.join(wddir, n)) for n in ('Update16.wd', 'Update11-15.wd', 'Graphics.wd')]


def read_any(wds, name):
    for w in wds:
        if name.lower() in w.entries:
            return w.read(name)
    return None


def circle_from_card(px, iw):
    out = bytearray(SIZE * SIZE * 4)
    s = 2 * R / SIZE
    for oy in range(SIZE):
        for ox in range(SIZE):
            acc = [0.0, 0.0, 0.0]
            cov = 0
            for sy in range(4):
                for sx in range(4):
                    fx = CX - R + (ox + (sx + .5) / 4) * s
                    fy = CY - R + (oy + (sy + .5) / 4) * s
                    if (fx - CX) ** 2 + (fy - CY) ** 2 > R * R:
                        continue
                    x0, y0 = int(fx - .5), int(fy - .5)
                    tx, ty = fx - .5 - x0, fy - .5 - y0
                    for c in range(3):
                        def g(x, y):
                            return px[(y * iw + x) * 4 + c]
                        acc[c] += (g(x0, y0) * (1 - tx) + g(x0 + 1, y0) * tx) * (1 - ty) + \
                                  (g(x0, y0 + 1) * (1 - tx) + g(x0 + 1, y0 + 1) * tx) * ty
                    cov += 1
            if cov:
                p = (oy * SIZE + ox) * 4
                out[p:p + 3] = bytes(min(255, int(a / cov + .5)) for a in acc)
                out[p + 3] = cov * 255 // 16
    return out


def shape(fn, rgb):
    """Anti-aliased procedural icon: fn(x, y) -> coverage 0..1 on a -1..1 square."""
    out = bytearray(SIZE * SIZE * 4)
    for oy in range(SIZE):
        for ox in range(SIZE):
            cov = 0.0
            for sy in range(4):
                for sx in range(4):
                    x = (ox + (sx + .5) / 4) / SIZE * 2 - 1
                    y = (oy + (sy + .5) / 4) / SIZE * 2 - 1
                    cov += fn(x, y)
            cov /= 16
            p = (oy * SIZE + ox) * 4
            inside = (((ox + .5) / SIZE * 2 - 1) ** 2 + ((oy + .5) / SIZE * 2 - 1) ** 2) <= 1
            if inside:
                bg = (24, 28, 32)
                out[p:p + 3] = bytes(int(bg[i] * (1 - cov) + rgb[i] * cov) for i in range(3))
                out[p + 3] = 255
    return out


def ring(x, y):
    r = math.hypot(x, y)
    return 1.0 if 0.89 <= r <= 1.0 else 0.0


def potion(x, y):
    if math.hypot(x, y + 0.12) < 0.42:                 # flask body
        return 1.0
    if abs(x) < 0.13 and -0.68 < y < -0.3:             # neck
        return 1.0
    if abs(x) < 0.22 and -0.78 < y < -0.66:            # rim
        return 1.0
    return 0.0


def debuff(x, y):
    # a drop
    if y > -0.05:
        return 1.0 if math.hypot(x, y - 0.18) < 0.42 else 0.0
    return 1.0 if abs(x) < (y + 0.75) * 0.6 and y > -0.75 else 0.0


def nice(card):
    n = card[len('MAGIC_'):]
    n = re.sub(r'^SUMMON_?', '', n)
    words = {'ADAMEGOLEM': 'Adamantium Golem', 'STONEGOLEM': 'Stone Golem', 'IRONGOLEM': 'Iron Golem',
             'HELLWARRIOR': 'Hell Warrior', 'HELLMASTER': 'Hell Master', 'AIR_ELEMENTAL': 'Air Elemental',
             'ARCHER': 'Skeleton Archer', 'SUMMONINGAURA': 'Summoning Aura'}
    return words.get(n, n.replace('_', ' ').title())


def main():
    wddir, par, out = sys.argv[1:4]
    os.makedirs(out, exist_ok=True)
    wds = archives(wddir)
    d = open(par, 'rb').read()
    made, names = 0, []
    for name, o in parread.records(d):
        if not name.startswith('MAGIC_'):
            continue
        try:
            vals = parread.parse(d, o)[-1]
        except Exception:
            continue
        prt = next((v for v in vals if isinstance(v, str) and v.lower().endswith('.prt')), None)
        if not prt:
            continue
        pd = read_any(wds, 'Particles\\' + prt)
        if not pd:
            continue
        tex = [t.decode() for t in re.findall(rb'Textures\\Particles\\Cards\\[A-Z0-9_]+\.DDS', pd, re.I)
               if b'_BUMP' not in t.upper()]
        if not tex:
            continue
        dds = read_any(wds, tex[0])
        if not dds or dds[84:88] != b'DXT5':
            continue
        iw, ih, px = dxt5.decode(dds)
        if (iw, ih) != (128, 256):
            continue
        dxt5.write_png(os.path.join(out, name + '.png'), SIZE, SIZE, circle_from_card(px, iw))
        names.append('%s=%s' % (name, nice(name)))
        made += 1
    white = shape(ring, (255, 255, 255))
    for i in range(0, len(white), 4):          # ring: white, alpha = coverage only
        if white[i + 3]:
            cov = (white[i] - 24) / (255 - 24)
            white[i:i + 4] = bytes((255, 255, 255, max(0, min(255, int(cov * 255 + .5)))))
    dxt5.write_png(os.path.join(out, '_RING.png'), SIZE, SIZE, white)
    dxt5.write_png(os.path.join(out, '_POTION.png'), SIZE, SIZE, shape(potion, (120, 190, 220)))
    dxt5.write_png(os.path.join(out, '_DEBUFF.png'), SIZE, SIZE, shape(debuff, (150, 210, 90)))
    open(os.path.join(out, 'names.txt'), 'w').write('\n'.join(sorted(names)) + '\n')
    print(made, 'spell icons ->', out)


if __name__ == '__main__':
    main()
