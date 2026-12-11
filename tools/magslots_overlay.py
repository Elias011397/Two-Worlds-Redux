"""Draw the IDD_ITEMS_MAGICSLOTS control rectangles of a Dialogs.rc onto a decoded panel texture (PNG), to check
that every slot sits on a painted socket. Texture pixel = dialog unit + (OX, OY).
usage: python magslots_overlay.py <tools_dir> <Dialogs.rc> <texture.png> <out.png> [zoom]"""
import re
import sys

sys.path.insert(0, sys.argv[1])
import dxt5  # noqa: E402

OX, OY = 38, 197


def rects(rc_path):
    txt = open(rc_path, encoding='latin-1').read()
    body = txt[txt.index('IDD_ITEMS_MAGICSLOTS DIALOG'):]
    body = body[:body.index('\nEND')]
    out = []
    for m in re.finditer(r'PUSHBUTTON\s+"",IDC_MAGICSLOT_(\d+),(\d+),(\d+),(\d+),(\d+)', body):
        i, x, y, w, h = map(int, m.groups())
        out.append((i, x + OX, y + OY, w, h))
    return out


def main():
    w, h, px = dxt5.read_png(sys.argv[3])
    z = int(sys.argv[5]) if len(sys.argv) > 5 else 3
    x0, y0, x1, y1 = 30, 175, 320, 535
    W, H = (x1 - x0) * z, (y1 - y0) * z
    out = bytearray(W * H * 4)
    for y in range(H):
        for x in range(W):
            p = ((y0 + y // z) * w + x0 + x // z) * 4
            out[(y * W + x) * 4:(y * W + x) * 4 + 4] = px[p:p + 4]
    for i, rx, ry, rw, rh in rects(sys.argv[2]):
        col = b'\x30\xff\x30\xff' if i < 3 else b'\xff\x40\xff\xff'
        X0, Y0, X1, Y1 = (rx - x0) * z, (ry - y0) * z, (rx + rw - x0) * z - 1, (ry + rh - y0) * z - 1
        for t in range(2):
            for x in range(X0, X1 + 1):
                for yy in (Y0 + t, Y1 - t):
                    out[(yy * W + x) * 4:(yy * W + x) * 4 + 4] = col
            for y in range(Y0, Y1 + 1):
                for xx in (X0 + t, X1 - t):
                    out[(y * W + xx) * 4:(y * W + xx) * 4 + 4] = col
        print(f'slot {i:2d}: texture x {rx}-{rx + rw}, y {ry}-{ry + rh}')
    dxt5.write_png(sys.argv[4], W, H, out, keep_alpha=False)


if __name__ == '__main__':
    main()
