"""Repaint the spell-slot frames of the magic tab background (DLGHERO_MAG*.DDS) for 4 boosters per spell:
the lone booster socket of each spell becomes a second pair, directly under (left/right spell) or above
(middle spell) the existing pair, matching mod/ui4/Interface/Dialogs.rc (texture = dialog units + (38,197)).

usage: python magslots_art.py <tools_dir> <in.dds> <out.dds|-> <preview.png> [variant]
  variant: widen (default) - the pointed tip is widened to the full frame width (frame keeps its height)
           taper           - the tip keeps its shape, the straight sides curve into it over a short taper
Only 4x4 blocks that change are re-encoded; the rest of the texture keeps its original bytes.
"""
import sys

sys.path.insert(0, sys.argv[1])
import dxt5  # noqa: E402

SHIFT = 62          # rows between the pair's top and the new pair's top (dialog 222 - 161 = 61, art 62)


class Img:
    def __init__(self, w, h, px):
        self.w, self.h, self.px = w, h, px
        self.src = bytes(px)          # original, for sampling
        self.dirty = set()

    def get(self, x, y):
        p = (y * self.w + x) * 4
        return self.src[p:p + 4]

    def sample(self, fx, y):
        """bilinear along x on the original"""
        x0 = int(fx)
        t = fx - x0
        a, b = self.get(x0, y), self.get(x0 + 1, y)
        return bytes(int(a[i] * (1 - t) + b[i] * t + 0.5) for i in range(4))

    def put(self, x, y, c, alpha=1.0):
        p = (y * self.w + x) * 4
        if alpha < 1.0:
            o = self.px[p:p + 4]
            c = bytes(int(o[i] * (1 - alpha) + c[i] * alpha + 0.5) for i in range(4))
        if self.px[p:p + 4] != c:
            self.px[p:p + 4] = c
            self.dirty.add((x // 4, y // 4))


def feather(x, x0, x1, f=5):
    d = min(x - x0, x1 - x)
    return 1.0 if d >= f else max(0.0, (d + 1) / (f + 1))


def band(img, x0, x1, src_y0, dst_y0, rows):
    """copy rows of the frame (straight sides + sockets) to dst, feathered at the side columns"""
    for r in range(rows):
        for x in range(x0, x1 + 1):
            img.put(x, dst_y0 + r, img.get(x, src_y0 + r), feather(x, x0, x1, 2))


def tip(img, x0, x1, cx, src_y0, src_y1, dst_y0, w_src, w_dst, down=True, taper=0):
    """stretch the tip rows [src_y0, src_y1) horizontally about cx so the source width w_src becomes w_dst at the
    start, easing back to 1:1 at the point; placed from dst_y0 going down (or up)"""
    n = src_y1 - src_y0
    for i in range(n):
        sy = src_y0 + i if down else src_y1 - 1 - i
        dy = dst_y0 + i if down else dst_y0 - i
        k = 1.0 - i / n                                   # 1 at the start, 0 at the point
        f = 1.0 + (w_dst / w_src - 1.0) * (k ** 0.8)
        for x in range(x0, x1 + 1):
            fx = cx + (x - cx) / f
            if fx < 1 or fx > img.w - 2:
                continue
            img.put(x, dy, img.sample(fx, sy), feather(x, x0, x1, 6))


def main():
    w, h, px = dxt5.decode(open(sys.argv[2], 'rb').read())
    img = Img(w, h, px)
    variant = sys.argv[5] if len(sys.argv) > 5 else 'widen'

    # left and right spells: new pair under the existing one, tip below it
    for x0, x1, cx in ((40, 128, 86), (219, 307, 263)):
        band(img, x0, x1, 356, 356 + SHIFT, 63)                       # rows 418..480
        if variant == 'widen':
            tip(img, x0 - 4, x1 + 4, cx, 478, 517, 481, 58, 86)
        else:
            tip(img, x0 - 4, x1 + 4, cx, 452, 517, 481, 76, 86)
    # middle spell: new pair above the existing one, arch above it
    band(img, 131, 217, 268, 268 - SHIFT, 62)                         # rows 206..267
    if variant == 'widen':
        tip(img, 127, 221, 174, 180, 210, 205, 70, 86, down=False)
    else:
        tip(img, 127, 221, 174, 175, 226, 205, 82, 86, down=False)

    if sys.argv[3] != '-':
        out = dxt5.encode_blocks(open(sys.argv[2], 'rb').read(), img.px, w, h, img.dirty)
        open(sys.argv[3], 'wb').write(out)
        print(f'{sys.argv[3]}: {len(img.dirty)} of {(w // 4) * (h // 4)} blocks re-encoded')
    dxt5.write_png(sys.argv[4], w, h, img.px, keep_alpha=False)


if __name__ == '__main__':
    main()
