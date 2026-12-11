"""Circle-crop Two Worlds spell card art: full art width, centred on the art. usage: crop_cards.py <tools> <WDFiles> <outdir> NAME..."""
import sys; sys.path.insert(0, sys.argv[1])
import wdlib, dxt5
CX, CY, R, OUT = 64.0, 105.0, 53.0, 96
w = wdlib.Wd(sys.argv[2] + '/Update11-15.wd')
def crop(name):
    iw, ih, px = dxt5.decode(w.read('Textures\\Particles\\Cards\\%s.DDS' % name))
    out = bytearray(OUT * OUT * 4)
    s = 2 * R / OUT
    for oy in range(OUT):
        for ox in range(OUT):
            acc = [0, 0, 0]; cov = 0
            for sy in range(4):
                for sx in range(4):
                    fx = CX - R + (ox + (sx + .5) / 4) * s
                    fy = CY - R + (oy + (sy + .5) / 4) * s
                    if (fx - CX) ** 2 + (fy - CY) ** 2 > R * R: continue
                    x0, y0 = int(fx - .5), int(fy - .5); tx, ty = fx - .5 - x0, fy - .5 - y0
                    for c in range(3):
                        g = lambda x, y: px[(y * iw + x) * 4 + c]
                        acc[c] += (g(x0, y0) * (1 - tx) + g(x0 + 1, y0) * tx) * (1 - ty) + (g(x0, y0 + 1) * (1 - tx) + g(x0 + 1, y0 + 1) * tx) * ty
                    cov += 1
            p = (oy * OUT + ox) * 4
            if cov:
                out[p:p + 3] = bytes(min(255, int(a / cov + .5)) for a in acc)
                out[p + 3] = cov * 255 // 16
    return out
for n in sys.argv[4:]:
    dxt5.write_png('%s/%s.png' % (sys.argv[3], n.lower()), OUT, OUT, crop(n))
    print(n)
