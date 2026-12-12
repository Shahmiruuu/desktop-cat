"""Draws the built-in pixel cat: a very fluffy brown tabby, based on photos.

Fur is thousands of short tapered strokes painted large, then shrunk to pixels.
"""
import math
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage

W, H, Q, S = 124, 106, 6, 3      # cell size in pixels, paint scale, sheet scale
FUR, LIGHT, PALE = (158, 127, 94), (192, 163, 125), (216, 192, 156)
DARK, BLACK = (98, 74, 55), (58, 45, 38)
CREAM, LINE = (246, 234, 214), (52, 38, 32)
AMBER, GOLD, NOSE, EAR = (206, 132, 40), (244, 190, 84), (204, 120, 104), (222, 172, 152)


def mix(a, b, t):
    t = min(1, max(0, t))
    return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def bump(x, mid, width):
    return math.exp(-((x - mid) / width) ** 2)


class Brush:
    def __init__(self):
        self.im = Image.new("RGBA", (W * Q, H * Q))
        self.d = ImageDraw.Draw(self.im)

    def oval(self, x, y, rx, ry, c):
        self.d.ellipse([(x - rx) * Q, (y - ry) * Q, (x + rx) * Q, (y + ry) * Q], fill=tuple(map(int, c)))

    def poly(self, pts, c):
        self.d.polygon([(x * Q, y * Q) for x, y in pts], fill=tuple(map(int, c)))

    def line(self, pts, c, w):
        self.d.line([(x * Q, y * Q) for x, y in pts], fill=tuple(map(int, c)), width=max(1, round(w * Q)), joint="curve")
        for x, y in (pts[0], pts[-1]):
            self.oval(x, y, w / 2, w / 2, c)

    def hair(self, x, y, ang, length, w, c):
        """One tapered, slightly curved lock."""
        bend = ang + .25
        mx, my = x + math.cos(ang) * length * .55, y + math.sin(ang) * length * .55
        ex, ey = mx + math.cos(bend) * length * .45, my + math.sin(bend) * length * .45
        nx, ny = -math.sin(ang) * w / 2, math.cos(ang) * w / 2
        self.poly([(x - nx, y - ny), (mx - nx * .8, my - ny * .8), (ex, ey), (mx + nx * .8, my + ny * .8), (x + nx, y + ny)], c)

    def fur(self, x, y, rx, ry, colour, flow, length, n=900, w=1.5, seed=1):
        """Fill an oval with fur. colour(u, v) and flow(u, v) use -1..1 coordinates."""
        r = random.Random(seed)
        self.oval(x, y, rx, ry, colour(0, 0))
        locks = []
        for _ in range(n):
            t, q = r.uniform(0, 2 * math.pi), math.sqrt(r.random())
            locks.append((q * math.cos(t), q * math.sin(t), r.uniform(-.22, .22), r.uniform(.7, 1.15), r.uniform(.94, 1.07)))
        # tips go over the roots of the next layer, like shingles
        locks.sort(key=lambda k: -(k[0] * math.cos(flow(0, .3)) + k[1] * math.sin(flow(0, .3))))
        for u, v, da, dl, shade in locks:
            c = tuple(min(255, ch * shade) for ch in colour(u, v))
            self.hair(x + u * rx, y + v * ry, flow(u, v) + da, length(u, v) * dl, w, c)


def body_colour(u, v):
    base = mix(FUR, LIGHT, (v + .1) * 1.1)
    wave = math.sin(u * 13 + v * 2.2 + math.sin(v * 4) * .5)
    stripe = max(0, wave) ** .8 * (1 - max(0, v) * .95)
    c = mix(base, mix(DARK, BLACK, .55), stripe * .95)
    return mix(c, BLACK, bump(v, -1.05, .5) * .8)


def chest_colour(u, v):
    c = mix(LIGHT, PALE, .5 - v * .5)
    return mix(c, DARK, (bump(v, -.1 - u*u*.25, .12) + bump(v, .5 - u*u*.25, .13)) * .65)


def face_colour(u, v):
    c = mix(FUR, LIGHT, abs(u) * .35 + max(0, v) * .6)
    # soft tabby "M": a hazy dark crown that fans out, with no hard bars
    crown = bump(v, -.85, .42)
    c = mix(c, mix(DARK, BLACK, .4), crown * (.58 + .36 * math.cos(u * 14)) * bump(u, 0, .7))
    c = mix(c, PALE, (bump(abs(u), .36, .17) * bump(v, -.22, .13)) * .75)      # pale brows
    c = mix(c, PALE, bump(abs(u), .34, .24) * bump(v, .38, .2) * .7)            # under the eyes
    c = mix(c, DARK, bump(v, .16 + abs(u) * .22, .07) * (abs(u) > .56) * 1.0)    # cheek line
    c = mix(c, DARK, bump(v, .52 + abs(u) * .12, .07) * (abs(u) > .6) * .8)
    return mix(c, CREAM, bump(u, 0, .34) * bump(v, .72, .3) * 1.1)              # muzzle


def tail(b, p, fat=9.5, seed=1):
    """A huge feather-duster tail: ringed brown at the base, nearly black at the tip."""
    r = random.Random(seed)
    (x0, y0), (x1, y1), (x2, y2) = p
    for i in range(44, -1, -1):
        t = i / 44
        x = (1-t)**2*x0 + 2*t*(1-t)*x1 + t*t*x2
        y = (1-t)**2*y0 + 2*t*(1-t)*y1 + t*t*y2
        ang = math.atan2(2*(1-t)*(y1-y0) + 2*t*(y2-y1), 2*(1-t)*(x1-x0) + 2*t*(x2-x1))
        wide = fat * (.45 + .62 * math.sin(math.pi * min(1, t * .78 + .08)))
        ring = max(0, math.sin(t * 21)) * .6
        c = mix(mix(FUR, DARK, .25 + t * .7), BLACK, ring * (1 - t) + max(0, t - .5) * 1.7)
        b.oval(x, y, wide * .7, wide * .7, c)
        for _ in range(24):
            side = r.uniform(-1, 1)
            px, py = x - math.sin(ang) * side * wide * .65, y + math.cos(ang) * side * wide * .65
            k = r.uniform(.85, 1.22)
            b.hair(px, py, ang + side * .85, wide * r.uniform(.5, .85), 1.5, tuple(min(255, q * k) for q in c))


def leg(b, x, y, fx, fy, far=False, w=9, seed=1):
    r = random.Random(seed)
    base = mix(FUR, DARK, .65) if far else mix(FUR, LIGHT, .3)
    b.line([(x, y), (fx, fy - 4)], base, w)
    n = 110
    for i in range(n):
        t = i / n
        side = r.uniform(-1, 1)
        band = max(0, math.sin(t * 15)) * .7
        c = mix(base, BLACK if far else DARK, band * (.5 if far else 1) + max(0, t - .72) * 2.2)
        b.hair(x + (fx - x) * t + side * w * .42, y + (fy - 4 - y) * t, math.pi / 2 + side * -.25, 3.4, 1.4, c)
    # round dark mitten with cream toes
    b.oval(fx + 1, fy - 3.6, 6, 3.9, mix(BLACK, DARK, .25))
    b.oval(fx + 3.4, fy - 2.7, 3.7, 2.8, mix(CREAM, DARK, .4) if far else CREAM)
    if not far:
        for k in (2.4, 4.7):
            b.line([(fx + k, fy - 2.4), (fx + k, fy - .7)], mix(CREAM, DARK, .5), .55)


def ear(b, x, y, k):
    b.poly([(x + k*21, y - 5), (x + k*21, y - 22), (x + k*19, y - 29.5), (x + k*16.5, y - 29), (x + k*4, y - 13)], DARK)
    b.poly([(x + k*18.5, y - 8), (x + k*18.8, y - 21), (x + k*17.8, y - 25.5), (x + k*8, y - 12)], EAR)
    r = random.Random(4)
    for _ in range(34):                                  # long pale tufts
        q = r.random()
        b.hair(x + k * (8 + q * 9), y - 9 - r.uniform(0, 3), math.atan2(-1, k * r.uniform(.1, .5)), r.uniform(5, 9), 1.2, mix(PALE, CREAM, r.random()))


def head(b, x, y, eyes="open", s=1.5, blep=False):
    for k in (-1, 1):
        ear(b, x, y, k)
    # cheek ruff first, then the face on top
    b.fur(x, y + 5, 22, 14, lambda u, v: mix(mix(LIGHT, FUR, .2), PALE, max(0, v) * .8),
          lambda u, v: math.atan2(v * .7 + .75, u * 1.7), lambda u, v: 4 + 4 * abs(u), 800, 1.5, 11)
    b.fur(x, y, 20, 17, face_colour, lambda u, v: math.atan2(v + .1, u * 1.2), lambda u, v: 2.6 + 1.6 * abs(u), 1700, 1.15, 5)
    cx = x + s
    if eyes == "open":
        for k in (-1, 1):
            ex, ey = cx + k * 8.6, y + 1
            b.oval(ex, ey, 5.4, 5.3, LINE)
            b.oval(ex, ey + .3, 4.6, 4.4, AMBER)
            b.oval(ex, ey + 1.8, 3.8, 2.7, GOLD)
            b.oval(ex, ey - .1, 2.8, 3.5, (34, 24, 22))       # big soft pupils
            b.oval(ex - 1.6, ey - 1.9, 1.55, 1.55, (255, 255, 255))
            b.oval(ex + 1.6, ey + 1.7, .75, .75, (255, 244, 220))
            b.line([(ex - 4.6, ey - 2.6), (ex, ey - 4.9), (ex + 4.6, ey - 2.6)], LINE, 1.3)   # soft upper lid
    else:
        for k in (-1, 1):
            ex, ey, up = cx + k * 8.6, y + 2, -1 if eyes == "happy" else 1
            b.line([(ex - 4.6, ey), (ex - 2.6, ey + up * 2.5), (ex, ey + up * 3.3), (ex + 2.6, ey + up * 2.5), (ex + 4.6, ey)], LINE, 1.35)
    b.oval(cx - 3.2, y + 10, 4.3, 3.3, CREAM)
    b.oval(cx + 3.2, y + 10, 4.3, 3.3, CREAM)
    b.oval(cx, y + 12.2, 3, 2.2, CREAM)
    if blep:
        b.oval(cx, y + 12.6, 1.7, 2.1, (238, 128, 138))
    b.line([(cx - 4, y + 10.4), (cx - 2.2, y + 11.6), (cx, y + 10), (cx + 2.2, y + 11.6), (cx + 4, y + 10.4)], mix(LINE, NOSE, .25), .85)
    b.poly([(cx - 2.4, y + 6.4), (cx + 2.4, y + 6.4), (cx + 1.2, y + 8.5), (cx, y + 9.3), (cx - 1.2, y + 8.5)], NOSE)
    for k in (-1, 1):
        for dy, e in ((8.5, 6.5), (10.2, 10.5), (11.8, 14.5)):
            b.line([(cx + k * 8, y + dy), (cx + k * 17, y + (dy + e) / 2 - .6), (cx + k * 25, y + e)], CREAM, .5)


def cell(fn):
    b = Brush()
    fn(b)
    a = np.array(b.im).astype(float)
    cover = a[..., 3:] / 255
    small = lambda z: z.reshape(H, Q, W, Q, -1).mean(axis=(1, 3))
    cov = small(cover)
    rgb = small(a[..., :3] * cover) / np.maximum(cov, 1e-6)
    m = cov[..., 0] > .45
    rgb = np.clip(rgb * np.linspace(1.07, .96, H)[:, None, None], 0, 255)
    out = np.zeros((H, W, 4), np.uint8)
    out[m] = np.concatenate([rgb[m], np.full((m.sum(), 1), 255)], axis=1).astype(np.uint8)
    out[ndimage.binary_dilation(m) & ~m] = (*map(int, mix(LINE, DARK, .3)), 255)
    return Image.fromarray(out)


back = lambda u, v: math.atan2(.45 + v * .55, -1 + u * .15)      # fur lies toward the tail
down = lambda u, v: math.atan2(1, u * .55 - .1)
ruff = lambda u, v: math.atan2(1, u * .9 + .15)


def walk(i):
    def f(b):
        sw, bob = [(8, 0), (2, 1.2), (-8, 0), (-2, 1.2)][i]
        y = 69 - bob
        tail(b, [(27, y - 2), (4, y - 2), (17 + [0, 2, 3, 1][i], y - 40)], 11.5)
        leg(b, 38, y + 10, 38 - sw, 101, True); leg(b, 72, y + 10, 72 + sw, 101, True)
        leg(b, 32, y + 10, 32 + sw, 102); leg(b, 66, y + 10, 66 - sw, 102)
        b.fur(50, y + 2, 30, 17, body_colour, back, lambda u, v: 6 + 3 * max(0, v), 1900, 1.5, 2)
        b.fur(76, y + 1, 12, 15, chest_colour, ruff, lambda u, v: 8, 500, 1.6, 4)
        head(b, 88, y - 21)
    return f


def run(i):
    def f(b):
        k, fr, y = [(-15, 18, 72), (-5, 7, 67), (13, -11, 70), (4, 8, 66)][i]
        tail(b, [(26, y), (14, y - 8), (12, y - 24 - [0, 4, 1, 5][i])], 11.5)
        leg(b, 37, y + 9, 40 + k, 100, True); leg(b, 72, y + 8, 70 + fr, 100, True)
        leg(b, 32, y + 9, 33 + k, 102); leg(b, 68, y + 8, 68 + fr * .8, 102)
        b.fur(52, y + 2, 32, 15, body_colour, back, lambda u, v: 7 + 2 * max(0, v), 1900, 1.5, 2)
        b.fur(78, y + 1, 11, 13, chest_colour, ruff, lambda u, v: 7, 450, 1.6, 4)
        head(b, 92, y - 16)
    return f


def seated(i, eyes, paw=False, blep=False):
    def f(b):
        sway = [0, 3, 6, 3][i]
        tail(b, [(40, 92), (6, 98), (16 - sway * .4, 58 - sway)], 11.5)
        b.fur(50, 78, 24, 23, body_colour, down, lambda u, v: 6, 1700, 1.5, 3)
        b.oval(42, 99.4, 8, 3.5, mix(BLACK, DARK, .25))
        b.oval(46.5, 100, 3.6, 2.7, CREAM)
        leg(b, 59, 80, 57, 103)
        if paw:
            py = 64 - i % 2 * 6
            b.line([(71, 76), (84, py + 4)], mix(FUR, LIGHT, .3), 9)
            b.line([(75, 70 + 2), (78, 78 - 2)], DARK, 1.8)
            b.oval(87, py, 5.6, 5.6, mix(BLACK, DARK, .25))
            b.oval(88.5, py - 2.2, 3.9, 3.2, CREAM)
        else:
            leg(b, 70, 80, 70, 103)
        b.fur(64, 66, 15, 16, chest_colour, ruff, lambda u, v: 8.5, 800, 1.7, 6)
        head(b, 64, 37 - (i % 2 if paw else 0), eyes, 1.5, blep)
    return f


def sleep(i):
    def f(b):
        r = [0, .8, 1.6, .8][i]
        b.fur(52, 83 - r, 35, 19 + r, body_colour, back, lambda u, v: 7, 2300, 1.5, 2)
        head(b, 88, 84, "shut", 0)
        tail(b, [(20, 88), (30, 103), (70, 97)], 9)
        b.oval(75, 100.5, 5.6, 3.5, mix(BLACK, DARK, .25))
        b.oval(78, 101, 3.6, 2.7, CREAM)
    return f


if __name__ == "__main__":
    rows = [[walk(i) for i in range(4)], [run(i) for i in range(4)],
            [seated(0, "open"), seated(1, "open"), seated(2, "shut"), seated(3, "open", blep=True)],
            [seated(i, "happy", True) for i in range(4)], [sleep(i) for i in range(4)]]
    sheet = Image.new("RGB", (W * 4 + 40, H * 5 + 48), (255, 0, 255))
    for r, row in enumerate(rows):
        for k, fn in enumerate(row):
            c = cell(fn)
            sheet.paste(c, (8 + k * (W + 8), 8 + r * (H + 8)), c)
    sheet.resize((sheet.width * S, sheet.height * S), Image.Resampling.NEAREST).save(
        Path(__file__).resolve().parent / "docs" / "example_sheet.png")
