# BWV 601 for Music 5000: https://github.com/acheton1984/music5000-bwv601
# Copyright (c) 2026 acheton1984. MIT licence: see LICENSE in the repository.
# Code written by Claude (AI) from the author's ideas, ears and direction.
"""Full-screen MODE 7 bust of Bach: 78 x 72 sixels (rows 0-23, columns 1-39),
contiguous graphics (cyan by default), with a caption on row 24.
Fills are drawn as shapes and thresholded; detail lines are laid exactly."""
import numpy as np
from PIL import Image, ImageDraw

W, H = 78, 72
AX = 1.2                     # a sixel is 1.2 times wider than tall
S = 8                        # supersampling

def mask(draw_fn):
    img = Image.new('L', (W * S, H * S), 0)
    draw_fn(ImageDraw.Draw(img), lambda x, y: (x * S, y * S))
    a = np.asarray(img, dtype=float).reshape(H, S, W, S).mean(axis=(1, 3)) / 255
    return a >= 0.5

def ellipse(cx, cy, r_phys_x, ry):
    rx = r_phys_x / AX
    return lambda d, P: d.ellipse([*P(cx - rx, cy - ry), *P(cx + rx, cy + ry)], fill=255)

def poly(pts):
    return lambda d, P: d.polygon([P(x, y) for x, y in pts], fill=255)

def union(*fns):
    def f(d, P):
        for fn in fns:
            fn(d, P)
    return f

CX = 39
# ---------------------------------------------------------------- shapes
face = mask(union(ellipse(CX, 28.5, 11.6, 13.2),       # narrower face
                  ellipse(CX, 40.2, 5.0, 3.6)))       # a definite chin
curls_l = [(26, 24), (22, 30), (25, 35), (21, 41), (24, 46), (20, 51)]
curls_r = [(2 * CX - x, y) for x, y in curls_l]
curl_r = (6.6, 5.4)          # physical x radius, y radius
wig = mask(union(
    ellipse(CX, 19, 20.5, 15),                       # crown
    poly([(24, 20), (54, 20), (58, 40), (20, 40)]),  # mass behind the face
    *[ellipse(x, y, *curl_r) for x, y in curls_l + curls_r]))
jabot = mask(union(poly([(34.5, 45.5), (43.5, 45.5), (43.5, 48), (34.5, 48)]),   # neckband
                   poly([(35.5, 48), (42.5, 48), (41.5, 53), (39, 55), (36.5, 53)])))  # short bib
coat = mask(union(
    poly([(16, 50), (27, 45), (51, 45), (62, 50), (68, 57), (70, 63), (63, 66),
          (15, 66), (8, 63), (10, 57)]),))
socle = mask(union(poly([(32, 66), (46, 66), (44, 68.9), (34, 68.9)]),
                   poly([(26, 70), (52, 70), (52, 71.9), (26, 71.9)])))

g = wig | face | jabot | coat | socle

def setp(x, y, v=False):
    if 0 <= x < W and 0 <= y < H:
        g[int(y), int(x)] = v

def line(x0, y0, x1, y1, v=False):
    x0, y0, x1, y1 = map(int, (round(x0), round(y0), round(x1), round(y1)))
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    while True:
        setp(x0, y0, v)
        if (x0, y0) == (x1, y1):
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy; x0 += sx
        if e2 <= dx:
            err += dx; y0 += sy

def outline(m, within):
    """Black 1-sixel border just outside mask m, where it meets white."""
    from scipy.ndimage import binary_dilation
    ring = binary_dilation(m, structure=np.ones((3, 3), bool)) & ~m & within
    g[ring] = False

# order matters: later shapes sit in front
outline(face, wig)
for x, y in curls_l + curls_r:
    c = mask(ellipse(x, y, *curl_r))
    # the lower edge of each curl separates it from the next
    from scipy.ndimage import binary_dilation
    ring = binary_dilation(c, structure=np.ones((3, 3), bool)) & ~c & g
    yy, xx = np.nonzero(ring)
    sel = (yy > y) & (abs(xx - x) * AX < curl_r[0] + 1) & ~face[yy, xx]
    g[yy[sel], xx[sel]] = False
outline(jabot, coat | wig)
# brows: low and drawn in towards the nose, the left a touch higher
line(32, 22, 35, 22); setp(36, 23); setp(42, 23); line(43, 22, 46, 22)
# eyes: heavy upper lids, pupils just below
line(33, 25, 36, 25); setp(34, 26); setp(35, 26)
line(42, 25, 45, 25); setp(43, 26); setp(44, 26)
# nose: bridge shadow and nostrils
line(39, 25, 38, 32); line(37, 33, 41, 33)
# a firm, faintly displeased mouth
line(37, 37, 41, 37); setp(36, 38); setp(42, 38)
# lapels down from the shoulders to the waist, buttons between them
line(33, 45, 36, 61); line(45, 45, 42, 61)
for y in (60, 63):
    setp(39, y); setp(38, y)
# coat seams at the shoulders
line(16, 51, 20, 64); line(62, 51, 58, 64)
# the cut of the bust, and the socle's mouldings
line(12, 66, 66, 66)

def cells():
    out = np.zeros((24, 39), dtype=np.uint8)
    wts = [(0, 0, 1), (0, 1, 2), (1, 0, 4), (1, 1, 8), (2, 0, 16), (2, 1, 64)]
    for r in range(24):
        for c in range(39):
            v = 0x20
            for dy, dx, w in wts:
                if g[r * 3 + dy, c * 2 + dx]:
                    v |= w
            out[r, c] = v
    return out

GFX = {'red': 0x91, 'magenta': 0x95, 'cyan': 0x96, 'white': 0x97}

def screen_bytes(caption='Johann Sebastian Bach  1685-1750', colour='cyan',
                 message='Please wait, setting up the organ...'):
    """1000 bytes of MODE 7 screen: 24 graphics rows plus a caption row.
    Row 0 of the picture is empty, so it carries a message."""
    rows = []
    for i, r in enumerate(cells()):
        if i == 0 and message:
            assert (r == 0x20).all()
            rows.append(bytes([0x85]) + message.center(38).encode().ljust(39))
            continue
        rows.append(bytes([GFX[colour]]) + bytes(r))
    cap = caption.center(38)
    rows.append(bytes([0x87]) + cap.encode().ljust(39))  # white text
    return b''.join(rows)

def preview(path, scale=2):
    im = Image.new('RGB', (40 * 16 * scale, 25 * 20 * scale), (0, 0, 0))
    d = ImageDraw.Draw(im)
    for y in range(H):
        for x in range(W):
            if g[y, x]:
                X = (x + 2) * 8 * scale
                d.rectangle([X, int(y * 20 / 3 * scale), X + 8 * scale - 1,
                             int((y + 1) * 20 / 3 * scale) - 1], fill=(255, 255, 255))
    im.save(path)

if __name__ == '__main__':
    preview('portrait_preview.png')
    open('portrait.bin', 'wb').write(screen_bytes())
