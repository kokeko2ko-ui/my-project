# -*- coding: utf-8 -*-
"""第1話の挿絵を「3Dミニチュア（ジオラマ）風」で描く。外部APIなし。
アイソメ投影＋面ごとの陰影＋接地影＋チルトシフトぼかしで模型写真に寄せる。"""
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1920, 1080
S = 2
RW, RH = W * S, H * S
SZ = (RW, RH)
K = math.cos(math.radians(30))
J = math.sin(math.radians(30))

# ---------------- 共通道具 ----------------

def vgrad(stops, size=SZ):
    w, h = size
    ys = np.linspace(0, 1, h)
    pos = np.array([s[0] for s in stops], np.float32)
    cols = np.array([s[1] for s in stops], np.float32)
    out = np.empty((h, 3), np.float32)
    for c in range(3):
        out[:, c] = np.interp(ys, pos, cols[:, c])
    return Image.fromarray(np.repeat(out[:, None, :], w, 1).astype(np.uint8), 'RGB')


def newlayer(size=SZ):
    im = Image.new('RGBA', size, (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def over(base, layer):
    return Image.alpha_composite(base.convert('RGBA'), layer).convert('RGB')


def glow(cx, cy, radius, color, falloff=2.2, size=SZ):
    w, h = size
    q = 4
    sw, sh = w // q, h // q
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    dd = np.sqrt((xx - cx / q) ** 2 + (yy - cy / q) ** 2) / max(radius / q, 1.0)
    a = np.clip(1 - dd, 0, 1) ** falloff
    return Image.fromarray((a[:, :, None] * np.array(color, np.float32)).astype(np.uint8),
                           'RGB').resize((w, h), Image.BICUBIC)


def screen(base, layer, amt=1.0):
    b = np.asarray(base, np.float32) / 255.0
    l = np.clip(np.asarray(layer, np.float32) / 255.0 * amt, 0, 1)
    return Image.fromarray((np.clip(1 - (1 - b) * (1 - l), 0, 1) * 255).astype(np.uint8), 'RGB')


def sh(col, f, tint=(1.0, 1.0, 1.0)):
    return tuple(min(255, int(col[i] * f * tint[i])) for i in range(3)) + \
           ((col[3],) if len(col) > 3 else (255,))


def saturate(img, f=1.22):
    a = np.asarray(img, np.float32)
    g = a.mean(2, keepdims=True)
    return Image.fromarray(np.clip(g + (a - g) * f, 0, 255).astype(np.uint8), 'RGB')


def tiltshift(img, center=.60, sharp=.12, soft=.34, maxblur=16):
    h = img.size[1]
    bl = img.filter(ImageFilter.GaussianBlur(maxblur * S))
    ys = np.abs(np.linspace(0, 1, h) - center)
    m = np.clip((ys - sharp) / max(soft - sharp, 1e-6), 0, 1) ** 1.3
    m = np.repeat(m[:, None, None], img.size[0], 1)
    o = np.asarray(img, np.float32) * (1 - m) + np.asarray(bl, np.float32) * m
    return Image.fromarray(o.astype(np.uint8), 'RGB')


def vignette(img, strength=.42):
    w, h = img.size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w / 2, h / 2
    dd = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2) / 1.4142
    m = 1 - strength * np.clip(dd, 0, 1) ** 2.1
    return Image.fromarray(np.clip(np.asarray(img, np.float32) * m[:, :, None], 0, 255).astype(np.uint8), 'RGB')


def bloom(img, thresh=218, blur=22, amt=.32):
    a = np.asarray(img, np.float32)
    mask = np.clip((a.mean(2) - thresh) / (255.0 - thresh), 0, 1)
    bi = Image.fromarray(np.clip(a * mask[:, :, None], 0, 255).astype(np.uint8), 'RGB')
    bi = bi.filter(ImageFilter.GaussianBlur(blur))
    return Image.fromarray(np.clip(a + np.asarray(bi, np.float32) * amt, 0, 255).astype(np.uint8), 'RGB')


def grain(img, amount=4.0, seed=0):
    rng = np.random.default_rng(seed)
    a = np.asarray(img, np.float32)
    return Image.fromarray(np.clip(a + rng.normal(0, amount, a.shape[:2])[:, :, None], 0, 255).astype(np.uint8), 'RGB')


def smoke(base, x0, y0, height, width, seed, color=(252, 248, 240), alpha=70, drift=0.0, n=130):
    rng = np.random.default_rng(seed)
    lay = Image.new('L', base.size, 0)
    d = ImageDraw.Draw(lay)
    for i in range(n):
        t = (i + 1) / n
        y = y0 - height * t
        x = x0 + math.sin(t * 3.1 + seed) * width * t * 1.2 + drift * height * t + rng.normal(0, width * .06)
        r = width * (.22 + 1.6 * t)
        d.ellipse([x - r, y - r * .8, x + r, y + r * .8], fill=max(int(alpha * (1 - t) ** .8 * min(1, t * 7)), 0))
    lay = lay.filter(ImageFilter.GaussianBlur(width * .5))
    out = base.copy(); out.paste(Image.new('RGB', base.size, color), (0, 0), lay)
    return out


def finish(img, seed=0, center=.58, sharp=.20, soft=.52, blur=9, sat=1.18, vig=.40):
    img = bloom(img)
    img = saturate(img, sat)
    img = tiltshift(img, center, sharp, soft, blur)
    img = vignette(img, vig)
    img = img.resize((W, H), Image.LANCZOS)
    return grain(img, 3.5, seed)

# ---------------- アイソメ描画 ----------------

TOP, LFT, RGT = 1.00, .82, .62          # 面ごとの明るさ（光は左上から）


class Iso:
    """back-to-front に積む。add(depth, fn) で貯めて render で一気に描く。"""

    def __init__(self, ox=RW * .50, oy=RH * .20, sc=78.0):
        self.ox, self.oy, self.sc = ox, oy, sc
        self.items = []

    def p(self, x, y, z=0.0):
        return (self.ox + (x - y) * K * self.sc,
                self.oy + (x + y) * J * self.sc - z * self.sc)

    def add(self, depth, fn):
        self.items.append((depth, len(self.items), fn))

    def render(self, img):
        lay, d = newlayer()
        for _, _, fn in sorted(self.items, key=lambda t: (t[0], t[1])):
            fn(d)
        return over(img, lay)

    # --- 形 ---
    def box(self, x, y, z, dx, dy, dz, col, depth=None, tint=(1, 1, 1), edge=None):
        P = self.p
        def fn(d):
            top = [P(x, y, z + dz), P(x + dx, y, z + dz), P(x + dx, y + dy, z + dz), P(x, y + dy, z + dz)]
            lf = [P(x, y + dy, z), P(x + dx, y + dy, z), P(x + dx, y + dy, z + dz), P(x, y + dy, z + dz)]
            rt = [P(x + dx, y, z), P(x + dx, y + dy, z), P(x + dx, y + dy, z + dz), P(x + dx, y, z + dz)]
            d.polygon(lf, fill=sh(col, LFT, tint))
            d.polygon(rt, fill=sh(col, RGT, tint))
            d.polygon(top, fill=sh(col, TOP, tint))
            if edge:
                for f in (top, lf, rt):
                    d.polygon(f, outline=edge)
        self.add(depth if depth is not None else x + y + z * .01, fn)

    def plate(self, x, y, z, dx, dy, col, depth=None, tint=(1, 1, 1)):
        P = self.p
        def fn(d):
            d.polygon([P(x, y, z), P(x + dx, y, z), P(x + dx, y + dy, z), P(x, y + dy, z)],
                      fill=sh(col, TOP, tint))
        self.add(depth if depth is not None else x + y - .001, fn)

    def cyl(self, x, y, z, r, h, col, depth=None, tint=(1, 1, 1)):
        P = self.p
        a = r * math.sqrt(2) * K * self.sc
        b = r * math.sqrt(2) * J * self.sc
        def fn(d):
            cx, cy0 = P(x, y, z)
            _, cy1 = P(x, y, z + h)
            d.ellipse([cx - a, cy0 - b, cx + a, cy0 + b], fill=sh(col, RGT, tint))
            d.rectangle([cx - a, cy1, cx + a, cy0], fill=sh(col, LFT, tint))
            d.ellipse([cx - a, cy1 - b, cx + a, cy1 + b], fill=sh(col, TOP, tint))
        self.add(depth if depth is not None else x + y + z * .01, fn)

    def ball(self, x, y, z, r, col, depth=None, tint=(1, 1, 1)):
        P = self.p
        rr = r * self.sc
        def fn(d):
            cx, cy = P(x, y, z + r)
            d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=sh(col, LFT + .10, tint))
            d.ellipse([cx - rr * .80, cy - rr * .92, cx + rr * .50, cy + rr * .30],
                      fill=sh(col, TOP, tint))
        self.add(depth if depth is not None else x + y + z * .01, fn)

    def cone(self, x, y, z, r, h, col, depth=None, tint=(1, 1, 1)):
        P = self.p
        a = r * math.sqrt(2) * K * self.sc
        b = r * math.sqrt(2) * J * self.sc
        def fn(d):
            cx, cy0 = P(x, y, z)
            _, cy1 = P(x, y, z + h)
            d.polygon([(cx - a, cy0), (cx + a, cy0), (cx, cy1)], fill=sh(col, RGT, tint))
            d.polygon([(cx - a, cy0), (cx, cy0 + b), (cx, cy1)], fill=sh(col, LFT, tint))
            d.chord([cx - a, cy0 - b, cx + a, cy0 + b], 0, 180, fill=sh(col, RGT, tint))
        self.add(depth if depth is not None else x + y + z * .01, fn)

    def roof(self, x, y, z, dx, dy, dz, col, depth=None, tint=(1, 1, 1)):
        """切妻屋根（y方向に棟）"""
        P = self.p
        def fn(d):
            rl = [P(x, y, z), P(x, y + dy, z), P(x + dx / 2, y + dy, z + dz), P(x + dx / 2, y, z + dz)]
            rr = [P(x + dx, y, z), P(x + dx, y + dy, z), P(x + dx / 2, y + dy, z + dz), P(x + dx / 2, y, z + dz)]
            gb = [P(x, y + dy, z), P(x + dx, y + dy, z), P(x + dx / 2, y + dy, z + dz)]
            d.polygon(rr, fill=sh(col, RGT, tint))
            d.polygon(gb, fill=sh(col, LFT - .12, tint))
            d.polygon(rl, fill=sh(col, TOP, tint))
        self.add(depth if depth is not None else x + y + z * .01, fn)

    def shadow(self, x, y, r=.62, alpha=74, depth=None):
        """接地影。x,y は中心。"""
        P = self.p
        a = r * math.sqrt(2) * K * self.sc
        b = r * math.sqrt(2) * J * self.sc
        def fn(d):
            cx, cy = P(x, y, .01)
            d.ellipse([cx - a * 1.15, cy - b * 1.15, cx + a * 1.15, cy + b * 1.15],
                      fill=(30, 22, 32, int(alpha * .45)))
            d.ellipse([cx - a, cy - b, cx + a, cy + b], fill=(26, 19, 28, alpha))
        self.add(depth if depth is not None else x + y - .02, fn)

    def person(self, x, y, z, hgt, body, head=(236, 198, 160), hat=None, depth=None):
        """ミニチュアの人（カプセル＋球）"""
        P = self.p
        r = hgt * .17
        def fn(d):
            cx, cy0 = P(x, y, z)
            _, cy1 = P(x, y, z + hgt * .74)
            a = r * math.sqrt(2) * K * self.sc
            d.ellipse([cx - a, cy0 - r * math.sqrt(2) * J * self.sc,
                       cx + a, cy0 + r * math.sqrt(2) * J * self.sc], fill=sh(body, RGT))
            d.rectangle([cx - a, cy1, cx + a, cy0], fill=sh(body, LFT))
            d.ellipse([cx - a, cy1 - a * .55, cx + a, cy1 + a * .55], fill=sh(body, TOP))
            _, hy = P(x, y, z + hgt * .74)
            hr = hgt * .20 * self.sc
            d.ellipse([cx - hr, hy - hr * 1.35, cx + hr, hy + hr * .35], fill=sh(head, LFT + .12))
            d.ellipse([cx - hr * .78, hy - hr * 1.30, cx + hr * .45, hy - hr * .35],
                      fill=sh(head, TOP))
            if hat:
                d.ellipse([cx - hr * 1.5, hy - hr * 1.75, cx + hr * 1.5, hy - hr * .95],
                          fill=sh(hat, TOP))
        self.add(depth if depth is not None else x + y + .02, fn)


def island(iso, nx, ny, top_col, side_col, thick=2.4, inset=0.0):
    """ジオラマの土台"""
    iso.box(inset, inset, -thick, nx - inset * 2, ny - inset * 2, thick, side_col,
            depth=-999, tint=(1, 1, 1))
    iso.plate(inset, inset, 0, nx - inset * 2, ny - inset * 2, top_col, depth=-998)


# ---------------- 色 ----------------
WOOD   = (206, 156, 100)
WOOD_D = (138, 96, 60)
BEAM   = (120, 84, 54)
EARTH  = (164, 126, 90)
SAND   = (214, 190, 150)
GRASS  = (132, 174, 100)
TATAMI = (210, 198, 142)
TILE   = (112, 122, 140)
RED    = (206, 72, 60)
CREAM  = (242, 234, 214)
IRON   = (78, 76, 84)
WATER  = (116, 172, 196)
SKIN   = (234, 196, 158)
NAVY   = (74, 88, 128)
INDIGO = (66, 90, 128)
CHAR   = (48, 40, 42)
PAPER  = (238, 230, 206)


def embers_on(img, iso, x, y, dx, dy, z, seed, n=700, r=5.0, gcol=(210, 92, 26)):
    rng = np.random.default_rng(seed)
    lay = Image.new('L', SZ, 0)
    d = ImageDraw.Draw(lay)
    for _ in range(n):
        px, py = iso.p(x + rng.uniform(0, dx), y + rng.uniform(0, dy), z)
        rr = rng.uniform(2, 7) * S
        d.ellipse([px - rr, py - rr * .6, px + rr, py + rr * .6], fill=int(rng.uniform(80, 255)))
    lay = lay.filter(ImageFilter.GaussianBlur(2.2 * S))
    out = img.copy(); out.paste(Image.new('RGB', SZ, (255, 150, 58)), (0, 0), lay)
    cx, cy = iso.p(x + dx / 2, y + dy / 2, z)
    return screen(out, glow(cx, cy, r * iso.sc, gcol, 2.0))


def lamp(img, iso, x, y, z, r, color, soft=2.3):
    cx, cy = iso.p(x, y, z)
    return screen(img, glow(cx, cy, r * iso.sc, color, soft))


def shoji(iso, x, y, z, dx, dz, depth, col=PAPER, fr=BEAM, nx=5, nz=4):
    iso.box(x, y, z, dx, .14, dz, col, depth=depth)
    for i in range(1, nx):
        iso.box(x + dx * i / nx, y - .03, z, .06, .18, dz, fr, depth=depth + .002)
    for j in range(1, nz):
        iso.box(x, y - .03, z + dz * j / nz, dx, .18, .06, fr, depth=depth + .002)


def planks(iso, x, y, dx, dy, depth, col=WOOD, line=(150, 108, 68), n=9, along='x'):
    iso.plate(x, y, .01, dx, dy, col, depth=depth)
    for i in range(1, n):
        if along == 'x':
            iso.box(x, y + dy * i / n, .012, dx, .035, .001, line, depth=depth + .001)
        else:
            iso.box(x + dx * i / n, y, .012, .035, dy, .001, line, depth=depth + .001)


def skewer_line(iso, x0, y0, z, n, length, depth, col=(104, 64, 38), gap=.52):
    for i in range(n):
        yy = y0 + i * gap
        iso.box(x0, yy, z, length, .22, .22, col, depth=depth)
        iso.box(x0 - 1.0, yy + .04, z + .03, 1.1, .13, .13, (218, 196, 150), depth=depth)


def toy_bird(iso, x, y, z, s, col, depth, comb=None, tail=None):
    iso.ball(x, y, z, .30 * s, col, depth=depth)
    iso.ball(x + .34 * s, y - .02 * s, z + .34 * s, .17 * s, col, depth=depth + .001)
    if comb:
        iso.box(x + .30 * s, y + .02 * s, z + .64 * s, .16 * s, .08 * s, .14 * s, comb,
                depth=depth + .002)
        iso.box(x + .52 * s, y + .04 * s, z + .46 * s, .18 * s, .07 * s, .07 * s, comb,
                depth=depth + .002)
    if tail:
        iso.box(x - .46 * s, y + .04 * s, z + .30 * s, .34 * s, .12 * s, .52 * s, tail,
                depth=depth + .001)


def toy_animal(iso, kind, x, y, z, s, col, depth):
    dark = tuple(int(c * .72) for c in col)
    iso.box(x + .10 * s, y + .06 * s, z, .14 * s, .12 * s, .34 * s, dark, depth=depth)
    iso.box(x + .10 * s, y + .36 * s, z, .14 * s, .12 * s, .34 * s, dark, depth=depth)
    iso.box(x + .70 * s, y + .06 * s, z, .14 * s, .12 * s, .34 * s, dark, depth=depth)
    iso.box(x + .70 * s, y + .36 * s, z, .14 * s, .12 * s, .34 * s, dark, depth=depth)
    iso.box(x, y, z + .32 * s, 1.0 * s, .54 * s, .40 * s, col, depth=depth + .001)
    hx, hz = x + .96 * s, z + .52 * s
    if kind == 'horse':
        iso.box(x + .80 * s, y + .14 * s, z + .64 * s, .20 * s, .24 * s, .42 * s, col,
                depth=depth + .002)
        iso.ball(x + 1.02 * s, y + .26 * s, z + .98 * s, .17 * s, col, depth=depth + .003)
        iso.box(x - .18 * s, y + .22 * s, z + .50 * s, .22 * s, .10 * s, .26 * s, dark,
                depth=depth + .002)
    elif kind == 'ox':
        iso.ball(hx, y + .26 * s, hz, .22 * s, col, depth=depth + .002)
        iso.box(x + .92 * s, y + .02 * s, z + .86 * s, .10 * s, .22 * s, .08 * s, CREAM,
                depth=depth + .003)
        iso.box(x + .92 * s, y + .42 * s, z + .86 * s, .10 * s, .22 * s, .08 * s, CREAM,
                depth=depth + .003)
        iso.box(x + .22 * s, y + .10 * s, z + .70 * s, .40 * s, .36 * s, .12 * s, col,
                depth=depth + .002)
    elif kind == 'dog':
        iso.ball(hx, y + .26 * s, hz, .19 * s, col, depth=depth + .002)
        iso.box(x + .94 * s, y + .06 * s, z + .78 * s, .08 * s, .12 * s, .18 * s, col,
                depth=depth + .003)
        iso.box(x + .94 * s, y + .40 * s, z + .78 * s, .08 * s, .12 * s, .18 * s, col,
                depth=depth + .003)
        iso.box(x - .16 * s, y + .22 * s, z + .64 * s, .24 * s, .10 * s, .12 * s, col,
                depth=depth + .002)
    elif kind == 'monkey':
        iso.ball(hx, y + .26 * s, hz, .21 * s, col, depth=depth + .002)
        iso.ball(x + .94 * s, y + .04 * s, z + .80 * s, .09 * s, col, depth=depth + .003)
        iso.ball(x + .94 * s, y + .46 * s, z + .80 * s, .09 * s, col, depth=depth + .003)
        iso.box(x - .34 * s, y + .22 * s, z + .40 * s, .36 * s, .09 * s, .46 * s, col,
                depth=depth + .002)


# ---------------- 奥行き（2マスごとの帯＋x）----------------

def D(x, y, bias=0.0):
    return int(y // 2) * 100 + x + bias


# ---------------- 舞台 ----------------

def stage(top, side, nx=18, ny=18, sc=106.0, oy=.115):
    iso = Iso(RW * .50, RH * oy, sc)
    island(iso, nx, ny, top, side)
    return iso


def backwalls(iso, h, col, col2=None, nx=18, ny=18):
    iso.box(0, 0, 0, nx, .5, h, col, depth=-900)
    iso.box(0, .5, 0, .5, ny - .5, h, col2 or tuple(int(c * .88) for c in col), depth=-895)


def pillars(iso, h, col=BEAM, nx=18, ny=18):
    for px, py in ((.8, .8), (nx - 1.4, .8), (.8, ny - 1.4)):
        iso.box(px, py, 0, .5, .5, h, col, depth=(-880 if py < 2 else -860))
    iso.box(.8, .8, h, nx - 2.0, .4, .4, col, depth=-875)
    iso.box(.8, .8, h, .4, ny - 2.0, .4, col, depth=-874)


# ---------------- 小物 ----------------

def stool(iso, x, y, col=(136, 96, 60)):
    iso.shadow(x, y, .34, 58, depth=D(x, y, -.02))
    iso.cyl(x, y, 0, .32, .66, col, depth=D(x, y))


def crate(iso, x, y, s=.9, col=(154, 114, 74)):
    iso.shadow(x + s / 2, y + s / 2, s * .55, 56, depth=D(x, y, -.02))
    iso.box(x, y, 0, s, s * .82, s * .70, col, depth=D(x, y))


def barrel(iso, x, y, r=.52, h=1.0, col=(146, 106, 66)):
    iso.shadow(x, y, r * 1.1, 58, depth=D(x, y, -.02))
    iso.cyl(x, y, 0, r, h, col, depth=D(x, y))
    iso.cyl(x, y, h * .5, r * 1.05, .07, (98, 70, 46), depth=D(x, y, .01))


def bottle(iso, x, y, z=0, col=(88, 114, 90)):
    iso.cyl(x, y, z, .11, .46, col, depth=D(x, y, .02))
    iso.cyl(x, y, z + .46, .045, .20, col, depth=D(x, y, .03))


def cupz(iso, x, y, z, col=CREAM, r=.15, h=.19):
    iso.cyl(x, y, z, r, h, col, depth=D(x, y, .04))


def tree(iso, x, y, s=1.0, col=(98, 142, 88)):
    iso.shadow(x, y, .52 * s, 62, depth=D(x, y, -.02))
    iso.cyl(x, y, 0, .15 * s, 1.0 * s, (120, 90, 60), depth=D(x, y))
    iso.ball(x, y, .90 * s, .72 * s, col, depth=D(x, y, .01))
    iso.ball(x - .34 * s, y + .2 * s, .62 * s, .50 * s, tuple(int(c * .9) for c in col),
             depth=D(x, y, .009))


def house(iso, x, y, w, dp, h, depth, wall=(154, 116, 76), roof=(158, 130, 114)):
    iso.box(x, y, 0, w, dp, h, wall, depth=depth)
    iso.roof(x - .35, y - .35, h, w + .7, dp + .7, h * .38, roof, depth=depth + .01)


def shelf(iso, x, y, z, w, depth, col=BEAM, n=5):
    iso.box(x, y, z, w, .45, .12, col, depth=depth)
    for i in range(n):
        bottle(iso, x + .45 + i * (w - .9) / max(n - 1, 1), y + .2, z + .12)


def zabuton(iso, x, y, col=(168, 86, 76)):
    iso.box(x - .55, y - .55, 0, 1.1, 1.1, .14, col, depth=D(x, y, -.01))


def firewood(iso, x, y, depth=None):
    dpt = depth if depth is not None else D(x, y)
    for i in range(3):
        iso.box(x, y + i * .30, 0, 1.6, .26, .26, (128, 94, 60), depth=dpt + i * .01)
    for i in range(2):
        iso.box(x + .2, y + .08 + i * .30, .26, 1.2, .24, .24, (140, 104, 66), depth=dpt + .05 + i * .01)


# ---------------- 9カット ----------------

def cut1():
    """現代の焼き鳥屋"""
    img = vgrad([(0, (34, 26, 38)), (.40, (56, 40, 44)), (.72, (88, 60, 54)), (1, (40, 30, 32))])
    iso = stage((152, 114, 90), (98, 72, 58))
    backwalls(iso, 3.7, (134, 98, 68))
    iso.box(0, .5, 2.7, 18, .16, 1.0, RED, depth=-890)
    planks(iso, .5, .5, 17.5, 17.5, -890, (152, 114, 90), (130, 96, 74), 10)
    shelf(iso, 2.0, .62, 1.5, 6.0, -888, n=6)
    shelf(iso, 9.0, .62, 1.5, 5.0, -887, n=5)
    for px, c, ht in ((7.6, INDIGO, 3.2), (11.8, (96, 82, 110), 3.1)):
        iso.shadow(px, 2.5, .58, 68, depth=D(px, 2.5, -.02))
        iso.person(px, 2.5, 0, ht, c, hat=(214, 210, 206), depth=D(px, 2.5))
    iso.cyl(16.2, 1.4, 0, .13, 3.7, BEAM, depth=D(16.2, 1.4))
    iso.box(13.2, 1.32, 3.3, 3.2, .18, .18, BEAM, depth=D(13.2, 1.4, .01))
    iso.box(3.0, 4.4, 0, 12.0, 2.2, 1.4, CHAR, depth=D(3.0, 4.4))
    img = iso.render(img)
    img = embers_on(img, iso, 3.3, 4.7, 11.4, 1.6, 1.4, 11, 1000)
    iso = Iso(RW * .50, RH * .115, 106.0)
    skewer_line(iso, 4.0, 4.8, 1.42, 4, 9.6, D(4.0, 4.8))
    iso.box(2.4, 8.4, 0, 13.4, 2.4, 1.8, WOOD_D, depth=D(2.4, 8.4))
    iso.plate(2.4, 8.4, 1.8, 13.4, 2.4, WOOD, depth=D(2.4, 8.4, .01))
    for i, cx2 in enumerate((4.0, 6.0, 8.2, 10.4, 12.6, 14.4)):
        cupz(iso, cx2, 9.3 + (i % 2) * .5, 1.8)
        if i % 2 == 0:
            bottle(iso, cx2 + .7, 9.0, 1.8)
    for i, (px, py, c) in enumerate(((3.8, 12.4, (84, 102, 146)), (7.0, 13.0, (176, 100, 86)),
                                     (10.4, 12.5, (96, 118, 112)), (13.6, 13.1, (150, 118, 86)))):
        iso.shadow(px, py, .58, 72, depth=D(px, py, -.03))
        stool(iso, px, py)
        iso.person(px, py, .64, 2.5, c, depth=D(px, py, .01))
    crate(iso, 1.2, 15.0); crate(iso, 2.3, 15.4, .8)
    barrel(iso, 16.2, 14.6)
    img = iso.render(img)
    lx, ly = iso.p(14.0, 1.4, 2.3)
    img = screen(img, glow(lx, ly, 3.0 * iso.sc, (176, 58, 34), 2.3))
    lay, d = newlayer()
    a, b = .50 * iso.sc, .74 * iso.sc
    d.ellipse([lx - a, ly - b, lx + a, ly + b], fill=(220, 78, 62, 255))
    for i in range(1, 6):
        yy = ly - b + 2 * b * i / 6
        kk = math.sqrt(max(0, 1 - ((yy - ly) / b) ** 2))
        d.line([(lx - a * kk, yy), (lx + a * kk, yy)], fill=(142, 42, 34, 150), width=int(2 * S))
    img = over(img, lay)
    img = lamp(img, iso, 9.0, 5.4, 1.5, 8.0, (186, 82, 26), 1.9)
    for i, (x, w_) in enumerate(((4.6, 13), (8.0, 16), (11.4, 13))):
        px, py = iso.p(x, 5.2, 1.6)
        img = smoke(img, px, py, RH * .17, w_ * S, 20 + i, alpha=60, drift=.05)
    return finish(img, 1)


def cut2():
    """1960年の食卓"""
    img = vgrad([(0, (40, 34, 46)), (.42, (60, 50, 54)), (.74, (92, 74, 64)), (1, (44, 36, 36))])
    iso = stage(TATAMI, (128, 112, 78))
    shoji(iso, 0, 0, 0, 18, 3.7, -900)
    iso.box(0, .5, 0, .5, 17.5, 3.7, (150, 118, 82), depth=-896)
    for i in range(1, 6):
        iso.box(.5, .5 + 17.0 * i / 6, .012, 17.0, .05, .001, (184, 172, 122), depth=-890)
    iso.box(11.8, .8, 0, 4.4, 1.5, 2.1, (118, 80, 52), depth=-885)
    for j in range(3):
        iso.box(11.9, .74, .25 + j * .62, 4.2, .08, .42, (146, 104, 66), depth=-884)
    iso.box(12.8, 1.0, 2.1, 1.5, 1.0, .8, (92, 84, 80), depth=-883)
    iso.cyl(14.9, 1.3, 2.1, .30, .55, (176, 150, 110), depth=-882)
    iso.box(2.2, .66, 1.5, 2.6, .08, 1.7, PAPER, depth=-884)
    for i, (px, py, c, ht) in enumerate(((9.0, 5.2, (92, 86, 112), 2.5),
                                         (5.4, 9.4, (158, 96, 86), 2.5),
                                         (12.8, 9.8, (104, 122, 108), 2.3),
                                         (8.8, 13.0, (122, 108, 142), 2.1))):
        zabuton(iso, px, py, (164, 86, 76) if i % 2 == 0 else (120, 104, 136))
        iso.shadow(px, py, .55, 66, depth=D(px, py, -.02))
        iso.person(px, py, .14, ht, c, depth=D(px, py))
    iso.shadow(9.2, 9.2, 2.9, 76, depth=D(9.2, 9.2, -.05))
    iso.cyl(9.2, 9.2, 0, 2.5, .95, (126, 82, 50), depth=D(9.2, 9.2))
    iso.cyl(9.2, 9.2, .95, 2.5, .06, (170, 114, 70), depth=D(9.2, 9.2, .01))
    iso.cyl(9.2, 9.0, 1.01, .98, .10, CREAM, depth=D(9.2, 9.0, .02))
    iso.box(8.82, 8.70, 1.11, .76, .58, .32, (158, 98, 50), depth=D(9.2, 9.0, .03))
    for bx, by in ((7.8, 10.4), (10.6, 10.2), (8.2, 7.9), (10.8, 8.1)):
        iso.cyl(bx, by, 1.01, .50, .44, CREAM, depth=D(bx, by, .04))
        iso.cyl(bx, by, 1.43, .42, .04, (248, 244, 236), depth=D(bx, by, .05))
        iso.box(bx + .5, by - .35, 1.02, 1.1, .06, .045, (212, 180, 126), depth=D(bx, by, .06))
    iso.cyl(10.0, 7.6, 1.01, .42, .50, (92, 92, 100), depth=D(10.0, 7.6, .04))
    iso.cyl(9.2, 8.4, 3.55, .05, 1.8, (70, 60, 56), depth=600)
    iso.cone(9.2, 8.4, 3.00, .72, .62, (116, 90, 70), depth=601)
    iso.ball(9.2, 8.4, 2.78, .20, (255, 240, 202), depth=602)
    img = iso.render(img)
    img = lamp(img, iso, 9.2, 8.4, 2.9, 4.4, (255, 212, 136), 2.0)
    img = lamp(img, iso, 9.2, 9.2, 1.2, 6.4, (150, 104, 48), 2.1)
    return finish(img, 2)


def cut3():
    """江戸の台所 ―― 野鳥は焼く、鶏は炒る"""
    img = vgrad([(0, (34, 28, 34)), (.44, (56, 44, 42)), (.74, (84, 62, 52)), (1, (38, 30, 30))])
    iso = stage((160, 128, 98), (106, 82, 62))
    backwalls(iso, 3.7, (126, 94, 66))
    pillars(iso, 3.3)
    shelf(iso, 1.6, .64, 1.6, 4.4, -888, n=4)
    for i in range(4):
        iso.cyl(7.0 + i * 1.0, .85, 1.72, .32, .26, (196, 180, 150), depth=-886)
    iso.box(6.6, .62, 1.55, 4.6, .42, .14, BEAM, depth=-887)
    barrel(iso, 16.0, 2.0, .85, 1.7, (122, 92, 62))
    firewood(iso, 14.4, 11.6)
    for i in range(3):
        crate(iso, 1.2 + i * .25, 12.4 + i * 1.3, .9 - i * .08)
    iso.shadow(4.2, 9.6, .58, 70, depth=D(4.2, 9.6, -.02))
    iso.person(4.2, 9.6, 0, 2.7, (122, 104, 82), depth=D(4.2, 9.6))
    iso.shadow(10.4, 10.6, .58, 70, depth=D(10.4, 10.6, -.02))
    iso.person(10.4, 10.6, 0, 2.6, (96, 108, 120), depth=D(10.4, 10.6))
    iso.shadow(5.4, 6.4, 1.15, 74, depth=D(5.4, 6.4, -.05))
    iso.cyl(5.4, 6.4, 0, 1.05, 1.15, (92, 80, 76), depth=D(5.4, 6.4))
    img = iso.render(img)
    img = embers_on(img, iso, 4.6, 5.6, 1.6, 1.6, 1.15, 31, 260, 3.2)
    iso2 = Iso(RW * .50, RH * .115, 106.0)
    iso2.box(4.1, 6.30, 1.30, 2.6, .16, .10, (216, 194, 150), depth=D(5.4, 6.3, .2))
    iso2.ball(5.5, 6.32, 1.34, .32, (124, 76, 46), depth=D(5.4, 6.3, .3))
    iso2.ball(5.90, 6.30, 1.56, .17, (124, 76, 46), depth=D(5.4, 6.3, .4))
    iso2.box(10.2, 4.4, 0, 4.8, 3.6, 1.7, (152, 120, 94), depth=D(10.2, 4.4))
    iso2.box(10.5, 7.9, .25, 1.6, .18, 1.0, (72, 58, 52), depth=D(10.5, 7.9))
    iso2.cyl(12.6, 6.2, 1.7, 1.55, 1.0, (74, 72, 78), depth=D(12.6, 6.2))
    iso2.cyl(12.6, 6.2, 2.60, 1.40, .10, (178, 120, 64), depth=D(12.6, 6.2, .01))
    for ox, oy_, rr in ((-.55, -.2, .28), (.15, .28, .32), (.60, -.32, .24)):
        iso2.ball(12.6 + ox, 6.2 + oy_, 2.68, rr, (208, 148, 82), depth=D(12.6, 6.2, .02))
    img = iso2.render(img)
    img = embers_on(img, iso2, 10.6, 7.95, 1.4, .12, .5, 35, 90, 2.0)
    img = lamp(img, iso2, 5.4, 6.4, 1.3, 4.2, (214, 96, 28), 2.0)
    img = lamp(img, iso2, 11.6, 7.4, .6, 3.4, (214, 96, 28), 2.1)
    px, py = iso2.p(5.4, 6.4, 1.6)
    img = smoke(img, px, py, RH * .16, 12 * S, 61, alpha=58)
    px, py = iso2.p(12.6, 6.2, 2.8)
    img = smoke(img, px, py, RH * .20, 20 * S, 62, alpha=76)
    return finish(img, 3)


def cut4():
    """明治の鳥屋"""
    img = vgrad([(0, (58, 66, 112)), (.26, (118, 92, 118)), (.46, (196, 124, 100)),
                 (.60, (238, 170, 112)), (.74, (150, 104, 84)), (1, (54, 40, 40))])
    iso = stage((172, 148, 122), (110, 88, 70))
    house(iso, .8, .8, 4.6, 3.6, 2.6, -890, (146, 112, 78), (162, 134, 116))
    house(iso, 13.2, 1.0, 4.2, 3.4, 2.5, -888, (150, 116, 80), (166, 138, 118))
    iso.box(5.6, 1.6, 0, 6.6, 4.6, 3.0, (158, 114, 72), depth=D(5.6, 1.6))
    iso.roof(5.2, 1.2, 3.0, 7.4, 5.4, 1.15, (168, 138, 116), depth=D(5.6, 1.6, .01))
    iso.box(5.9, 6.4, 0, 6.0, 1.3, 1.5, WOOD_D, depth=D(5.9, 6.4))
    iso.plate(5.9, 6.4, 1.5, 6.0, 1.3, WOOD, depth=D(5.9, 6.4, .01))
    iso.box(5.9, 6.3, 2.55, 6.0, .14, .14, BEAM, depth=D(5.9, 6.3, .02))
    for i in range(5):
        bx = 6.3 + i * 1.3
        iso.box(bx, 6.26, 1.75, .20, .20, .80, (112, 70, 48), depth=D(bx, 6.3, .03))
        iso.ball(bx + .10, 6.37, 1.70, .26, (130, 84, 56), depth=D(bx, 6.3, .04))
    iso.box(11.0, 6.32, 1.55, 1.0, .08, .80, CREAM, depth=D(11.0, 6.3, .05))
    iso.box(11.12, 6.28, 1.92, .70, .06, .10, (176, 54, 44), depth=D(11.0, 6.3, .06))
    iso.cyl(13.4, 6.0, 0, .11, 2.9, BEAM, depth=D(13.4, 6.0))
    iso.ball(13.4, 6.0, 2.3, .40, (214, 84, 66), depth=D(13.4, 6.0, .01))
    tree(iso, 2.4, 7.4, 1.3)
    for i, (px, py, c, ht, ht2) in enumerate(((8.4, 9.0, (78, 74, 96), 3.0, (168, 142, 104)),
                                              (9.8, 10.4, (120, 96, 80), 2.2, None),
                                              (3.6, 12.0, (92, 86, 112), 3.0, None),
                                              (14.0, 11.0, (134, 92, 80), 2.9, (168, 142, 104)))):
        iso.shadow(px, py, .56, 76, depth=D(px, py, -.02))
        iso.person(px, py, 0, ht, c, hat=ht2, depth=D(px, py))
    iso.box(13.8, 13.6, .3, 2.6, 1.5, .85, (146, 108, 72), depth=D(13.8, 13.6))
    iso.cyl(14.0, 13.7, .0, .58, .24, (108, 80, 54), depth=D(13.8, 13.6, .01))
    iso.cyl(14.0, 14.9, .0, .58, .24, (108, 80, 54), depth=D(13.8, 13.6, .02))
    tree(iso, 16.4, 8.6, 1.1)
    crate(iso, 1.4, 10.4); crate(iso, 2.4, 11.6, .8); barrel(iso, 1.6, 14.2)
    for rx, ry in ((6.2, 15.2), (9.4, 16.0), (4.0, 16.4)):
        iso.ball(rx, ry, 0, .30, (142, 130, 116), depth=D(rx, ry))
    toy_animal(iso, 'dog', 6.6, 12.4, 0, .9, (168, 138, 100), D(6.6, 12.4))
    img = iso.render(img)
    img = lamp(img, iso, 8.9, 5.0, 2.0, 7.0, (186, 108, 44), 2.1)
    img = lamp(img, iso, 13.4, 6.0, 2.5, 2.6, (190, 70, 44), 2.2)
    return finish(img, 4, vig=.36)


def cut5():
    """675年の禁令"""
    img = vgrad([(0, (40, 34, 38)), (.44, (62, 50, 44)), (.74, (96, 72, 54)), (1, (42, 32, 30))])
    iso = stage((190, 152, 108), (122, 90, 62))
    planks(iso, .4, .4, 17.2, 17.2, -890, (190, 152, 108), (158, 120, 80), 12)
    backwalls(iso, 3.7, (130, 96, 68))
    pillars(iso, 3.3)
    for i in range(3):
        iso.box(3.2 + i * 4.2, .62, .9, 3.4, .10, 1.9, (178, 60, 50), depth=-888)
    iso.shadow(3.0, 8.8, .60, 70, depth=D(3.0, 8.8, -.02))
    iso.person(3.0, 8.8, 0, 3.5, (86, 72, 96), hat=(44, 40, 48), depth=D(3.0, 8.8))
    for px, py in ((2.0, 5.0), (2.4, 12.4)):
        zabuton(iso, px, py, (128, 104, 140))
        iso.shadow(px, py, .55, 64, depth=D(px, py, -.02))
        iso.person(px, py, .14, 2.6, (104, 92, 116), hat=(44, 40, 48), depth=D(px, py))
    iso.box(5.0, 7.4, .02, 10.4, 2.4, .12, PAPER, depth=D(5.0, 7.4))
    iso.cyl(5.0, 8.6, .08, .26, .12, (112, 74, 46), depth=D(5.0, 7.4, .01))
    iso.cyl(15.4, 8.6, .08, .26, .12, (112, 74, 46), depth=D(5.0, 7.4, .02))
    kinds = (('ox', (104, 86, 74)), ('horse', (140, 100, 68)),
             ('dog', (168, 136, 96)), ('monkey', (144, 98, 80)))
    for i, (k, c) in enumerate(kinds):
        bx = 5.6 + i * 2.05
        iso.shadow(bx + .55, 8.5, .48, 60, depth=D(bx, 8.0, .10 + i * .01))
        toy_animal(iso, k, bx, 8.0, .14, 1.15, c, D(bx, 8.0, .20 + i * .01))
    iso.shadow(14.3, 8.5, .48, 60, depth=D(14.0, 8.0, .30))
    toy_bird(iso, 14.4, 8.1, .14, 1.45, (78, 70, 74), D(14.0, 8.0, .40), comb=RED, tail=(60, 54, 58))
    for px, py in ((1.4, 14.2), (16.2, 13.8)):
        iso.cyl(px, py, 0, .46, .56, (86, 80, 76), depth=D(px, py))
    for px, py, c in ((5.0, 13.0, (112, 96, 120)), (9.2, 13.8, (96, 108, 118)),
                      (13.2, 13.2, (124, 100, 92))):
        zabuton(iso, px, py, (132, 106, 142))
        iso.shadow(px, py, .55, 64, depth=D(px, py, -.02))
        iso.person(px, py, .14, 2.7, c, hat=(44, 40, 48), depth=D(px, py))
    img = iso.render(img)
    cx, cy = iso.p(14.4, 8.3, .55)
    lay, d = newlayer()
    d.ellipse([cx - 1.6 * iso.sc, cy - 1.05 * iso.sc, cx + 1.6 * iso.sc, cy + 1.05 * iso.sc],
              outline=(198, 56, 44, 235), width=int(7 * S))
    img = over(img, lay)
    for px, py in ((1.4, 14.2), (16.2, 13.8)):
        img = lamp(img, iso, px, py, .6, 2.4, (200, 110, 40), 2.2)
    img = lamp(img, iso, 12.0, 3.0, 3.4, 9.0, (168, 118, 54), 2.2)
    return finish(img, 5)


def cut6():
    """朝を呼ぶ鶏"""
    img = vgrad([(0, (44, 62, 116)), (.22, (96, 104, 146)), (.40, (190, 136, 128)),
                 (.54, (248, 180, 112)), (.64, (255, 216, 148)), (.76, (150, 140, 110)),
                 (1, (54, 52, 44))])
    iso = stage((128, 164, 104), (124, 96, 66))
    for i in range(3):
        for j in range(3):
            px, py = 1.0 + i * 5.5, 1.0 + j * 3.0
            iso.plate(px, py, .02, 4.7, 2.2, WATER, depth=-880 + i + j * 3)
            iso.box(px, py, .02, 4.7, .13, .20, (112, 146, 86), depth=-870 + i + j * 3)
            iso.box(px, py + 2.2, .02, 4.7, .13, .20, (112, 146, 86), depth=-869 + i + j * 3)
    house(iso, 12.6, 10.2, 4.0, 3.2, 2.0, D(12.6, 10.2), (184, 158, 118), (164, 136, 114))
    tree(iso, 10.8, 13.6, 1.5); tree(iso, 16.4, 13.0, 1.2); tree(iso, 1.6, 12.6, 1.3)
    fy = 10.6
    for i in range(9):
        iso.box(.5 + i * 2.1, fy, 0, .26, .26, 1.5, (108, 78, 54), depth=D(.5 + i * 2.1, fy))
    iso.box(.5, fy + .04, 1.15, 17.0, .15, .15, (122, 90, 60), depth=D(.5, fy, .5))
    iso.box(.5, fy + .04, .55, 17.0, .15, .15, (122, 90, 60), depth=D(.5, fy, .6))
    iso.shadow(6.4, 13.4, .95, 72, depth=D(6.4, 13.4, -.05))
    toy_bird(iso, 6.4, 13.0, 0, 2.8, (186, 132, 84), D(6.4, 13.0), comb=RED, tail=(96, 66, 48))
    for hx, hy, sclr in ((3.4, 14.6, 1.3), (8.8, 15.0, 1.2), (4.9, 16.0, 1.1)):
        iso.shadow(hx, hy + .2, .45, 62, depth=D(hx, hy, -.05))
        toy_bird(iso, hx, hy, 0, sclr, (222, 206, 182), D(hx, hy), comb=(198, 96, 80))
    img = iso.render(img)
    sx, sy = iso.p(12.0, .2, 3.2)
    img = screen(img, glow(sx, sy, 7.2 * iso.sc, (255, 196, 96), 2.3))
    return finish(img, 6, vig=.32)


def cut7():
    """平安の宴の鳥焼物"""
    img = vgrad([(0, (36, 30, 38)), (.44, (58, 46, 44)), (.74, (92, 68, 54)), (1, (40, 30, 30))])
    iso = stage(TATAMI, (124, 108, 76))
    for i in range(1, 6):
        iso.box(.5, .5 + 17.0 * i / 6, .012, 17.0, .06, .001, (186, 174, 124), depth=-890)
    backwalls(iso, 3.7, (120, 88, 64))
    shoji(iso, 3.2, .46, .5, 11.4, 2.9, -893)
    pillars(iso, 3.3)
    for i in range(3):
        iso.box(2.6 + i * 2.1, 2.0, 0, 2.0, .14, 2.0, (206, 190, 150), depth=-870 + i)
        iso.box(2.6 + i * 2.1, 2.0, 0, .10, .14, 2.0, (142, 56, 48), depth=-869 + i)
    for i, (px, py, c) in enumerate(((4.2, 4.8, (94, 70, 108)), (8.2, 4.2, (72, 92, 110)),
                                     (12.2, 4.8, (118, 78, 72)), (15.0, 7.0, (88, 104, 86)),
                                     (1.8, 7.2, (128, 96, 72)))):
        zabuton(iso, px, py, (140, 60, 52))
        iso.shadow(px, py, .58, 66, depth=D(px, py, -.02))
        iso.person(px, py, .14, 3.0, c, hat=(42, 38, 44), depth=D(px, py))
    for i, px in enumerate((3.2, 6.9, 10.6, 14.3)):
        py = 8.2
        iso.shadow(px + .95, py + .75, 1.0, 64, depth=D(px, py, -.05))
        iso.box(px, py, 0, 2.0, 1.6, .36, (160, 50, 42), depth=D(px, py))
        iso.plate(px + .1, py + .1, .36, 1.8, 1.4, (194, 66, 52), depth=D(px, py, .01))
        iso.ball(px + 1.0, py + .72, .38, .36, (128, 80, 48), depth=D(px, py, .02))
        iso.ball(px + 1.38, py + .64, .56, .18, (128, 80, 48), depth=D(px, py, .03))
        cupz(iso, px + .35, py + .42, .36, (238, 232, 216), .16, .18)
    for px in (1.4, 16.0):
        iso.cyl(px, 10.4, 0, .45, .18, (62, 52, 50), depth=D(px, 10.4))
        iso.cyl(px, 10.4, .18, .10, 2.4, (70, 58, 54), depth=D(px, 10.4, .01))
        iso.cyl(px, 10.4, 2.58, .22, .45, CREAM, depth=D(px, 10.4, .02))
    iso.cyl(8.8, 12.4, 0, .45, .70, (116, 92, 78), depth=D(8.8, 12.4))
    iso.ball(8.8, 12.4, .70, .50, (168, 104, 128), depth=D(8.8, 12.4, .01))
    img = iso.render(img)
    for px in (1.4, 16.0):
        cx, cy = iso.p(px, 10.4, 3.2)
        lay, d = newlayer()
        d.polygon([(cx, cy - .50 * iso.sc), (cx + .17 * iso.sc, cy),
                   (cx - .17 * iso.sc, cy)], fill=(255, 212, 128, 255))
        img = over(img, lay)
        img = screen(img, glow(cx, cy, 4.6 * iso.sc, (190, 128, 50), 2.1))
    img = lamp(img, iso, 9.0, 9.0, .4, 8.0, (150, 96, 40), 2.2)
    return finish(img, 7)


def cut8():
    """明治の屋台"""
    img = vgrad([(0, (26, 30, 56)), (.34, (44, 42, 64)), (.66, (76, 56, 54)), (1, (34, 26, 30))])
    iso = stage((118, 104, 98), (78, 66, 62))
    for i in range(1, 7):
        iso.box(.5, .5 + 17.0 * i / 7, .012, 17.0, .05, .001, (100, 88, 84), depth=-890)
    house(iso, .6, .6, 4.8, 3.2, 3.2, -892, (118, 106, 108), (132, 118, 118))
    house(iso, 12.8, .8, 4.4, 2.8, 2.8, -891, (122, 110, 110), (136, 122, 120))
    for i in range(3):
        iso.box(1.2 + i * 1.5, .52, 1.2, .9, .08, 1.0, (190, 148, 72), depth=-889)
    for i in range(2):
        iso.box(13.4 + i * 1.6, .72, 1.1, .9, .08, 1.0, (190, 148, 72), depth=-888)
    iso.cyl(2.2, 5.0, 0, .14, 3.4, (62, 58, 62), depth=D(2.2, 5.0))
    iso.box(1.9, 4.7, 3.4, .6, .6, .7, (70, 66, 70), depth=D(2.2, 5.0, .01))
    iso.shadow(9.6, 4.2, .58, 70, depth=D(9.6, 4.2, -.02))
    iso.person(9.6, 4.2, 0, 3.0, INDIGO, hat=(206, 198, 186), depth=D(9.6, 4.2))
    iso.box(5.8, 5.6, 0, 8.8, 3.0, 1.6, (134, 94, 60), depth=D(5.8, 5.6))
    img = iso.render(img)
    img = embers_on(img, iso, 6.3, 6.0, 7.8, 1.2, 1.6, 81, 700, 4.0)
    iso2 = Iso(RW * .50, RH * .115, 106.0)
    skewer_line(iso2, 6.8, 6.1, 1.62, 3, 6.8, D(6.8, 6.1))
    iso2.plate(5.8, 7.4, 1.6, 8.8, 1.2, WOOD, depth=D(5.8, 7.4))
    for px in (6.0, 14.2):
        iso2.cyl(px, 5.8, 1.6, .10, 2.6, BEAM, depth=D(px, 5.8))
        iso2.cyl(px, 8.4, 1.6, .10, 2.6, BEAM, depth=D(px, 8.4))
    iso2.roof(5.4, 5.2, 4.2, 9.6, 3.8, .9, (162, 128, 100), depth=D(5.4, 8.5, .5))
    iso2.ball(13.4, 8.2, 3.5, .42, (214, 84, 66), depth=D(13.4, 8.2, .6))
    for i, (px, py, c, ht) in enumerate(((7.0, 10.6, (86, 80, 104), 3.0),
                                         (10.4, 11.4, (132, 96, 78), 2.9),
                                         (13.4, 10.8, (94, 104, 96), 3.0))):
        iso2.shadow(px, py, .58, 74, depth=D(px, py, -.02))
        iso2.person(px, py, 0, ht, c, depth=D(px, py))
    barrel(iso2, 2.4, 11.0); barrel(iso2, 3.3, 12.2, .48, .9)
    crate(iso2, 15.4, 13.0)
    img = iso2.render(img)
    img = lamp(img, iso2, 2.2, 5.0, 3.6, 5.2, (236, 200, 126), 2.2)
    img = lamp(img, iso2, 13.4, 8.2, 3.5, 2.6, (196, 72, 46), 2.2)
    img = lamp(img, iso2, 10.0, 6.6, 1.7, 7.0, (206, 94, 28), 2.0)
    for i, (x, w_) in enumerate(((7.2, 13), (10.0, 16), (12.8, 12))):
        px, py = iso2.p(x, 6.4, 1.8)
        img = smoke(img, px, py, RH * .18, w_ * S, 90 + i, alpha=66, drift=-.04)
    return finish(img, 8)


def cut9():
    """縄文のたき火から、弥生の舟へ"""
    img = vgrad([(0, (48, 64, 110)), (.26, (120, 120, 148)), (.46, (228, 172, 118)),
                 (.58, (255, 220, 158)), (.72, (142, 122, 108)), (1, (46, 40, 42))])
    iso = stage((106, 160, 184), (64, 106, 128))
    for i in range(7):
        iso.box(.6, 1.2 + i * 2.3, .02, 16.8, .18, .05, (158, 202, 216), depth=-880 + i)
    iso.box(.6, 5.6, 0, 8.8, 11.8, .55, SAND, depth=-870)
    iso.plate(.6, 5.6, .55, 8.8, 11.8, (224, 200, 158), depth=-869)
    house(iso, 1.0, 6.2, 3.2, 2.8, 1.5, D(1.0, 6.2), (168, 142, 106), (156, 130, 102))
    tree(iso, 7.4, 6.6, 1.2, (102, 138, 92))
    for rx, ry, rr in ((1.2, 9.6, .65), (7.6, 8.4, .5), (2.6, 16.2, .8), (6.4, 15.0, .55)):
        iso.ball(rx, ry, .55, rr, (134, 124, 112), depth=D(rx, ry))
    for i in range(3):
        iso.box(6.0, 11.0 + i * .5, .55, .18, .18, 1.5, (128, 100, 70), depth=D(6.0, 11.0))
    iso.box(6.0, 11.0, 1.95, .18, 1.2, .14, (128, 100, 70), depth=D(6.0, 11.0, .01))
    for i in range(3):
        iso.ball(6.05, 11.15 + i * .45, 1.55, .20, (150, 112, 86), depth=D(6.0, 11.0, .02))
    iso.shadow(3.1, 10.6, 1.0, 70, depth=D(3.1, 10.6, -.05))
    for ax, ay in ((2.5, 10.2), (3.7, 10.2), (3.1, 9.6), (3.1, 11.2)):
        iso.box(ax - .45, ay - .12, .55, .9, .24, .16, (98, 74, 56), depth=D(3.1, 10.6))
    iso.shadow(1.8, 12.6, .55, 66, depth=D(1.8, 12.6, -.02))
    iso.person(1.8, 12.6, .55, 2.6, (122, 96, 76), depth=D(1.8, 12.6))
    iso.shadow(5.0, 12.0, .55, 66, depth=D(5.0, 12.0, -.02))
    iso.person(5.0, 12.0, .55, 2.3, (104, 86, 70), depth=D(5.0, 12.0))
    iso.box(2.3, 9.2, 1.25, 1.8, .12, .09, (208, 186, 144), depth=D(3.1, 10.6, .3))
    iso.ball(3.3, 9.22, 1.32, .27, (114, 76, 50), depth=D(3.1, 10.6, .4))
    iso.box(11.6, 5.2, .10, 2.0, 6.0, .55, (86, 68, 60), depth=D(11.6, 5.2))
    iso.plate(11.7, 5.3, .65, 1.8, 5.8, (114, 90, 74), depth=D(11.6, 5.2, .01))
    iso.cyl(12.6, 8.2, .65, .09, 2.8, (86, 68, 60), depth=D(12.6, 8.2))
    for i in range(3):
        iso.box(11.9, 5.9 + i * .75, .65, 1.4, .48, .72, (178, 152, 94), depth=D(11.9, 5.9, i * .01))
    iso.person(12.6, 9.2, .65, 1.8, (110, 98, 82), depth=D(12.6, 9.2))
    toy_bird(iso, 12.6, 5.5, .65, 1.0, (66, 60, 62), D(12.6, 5.5), comb=RED, tail=(50, 46, 50))
    img = iso.render(img)
    img = embers_on(img, iso, 2.6, 9.8, 1.0, 1.0, .62, 95, 170, 2.8, (226, 110, 34))
    lay, d = newlayer()
    for i, (dx, dy, hh) in enumerate(((-.25, -.1, 1.0), (.1, .15, 1.3), (.35, -.2, .85))):
        bx, by = iso.p(3.1 + dx, 10.6 + dy, .62)
        _, ty = iso.p(3.1 + dx, 10.6 + dy, .62 + hh)
        d.polygon([(bx - .24 * iso.sc, by), (bx + .24 * iso.sc, by), (bx, ty)],
                  fill=(255, 190 - i * 16, 92, 235))
    img = over(img, lay)
    img = lamp(img, iso, 3.1, 10.6, .8, 4.8, (226, 104, 30), 2.0)
    sx, sy = iso.p(15.4, .8, 2.8)
    img = screen(img, glow(sx, sy, 7.2 * iso.sc, (255, 200, 110), 2.3))
    px, py = iso.p(3.1, 10.6, 1.5)
    img = smoke(img, px, py, RH * .18, 14 * S, 97, alpha=58, drift=.05)
    return finish(img, 9, vig=.34)


CUTS = [
    ("01_フック_現代の焼き鳥", cut1), ("02_1960年の食卓", cut2),
    ("03_江戸_野鳥は焼く鶏は炒る", cut3), ("04_明治の鳥屋", cut4),
    ("05_675年の禁令", cut5), ("06_朝を呼ぶ鶏", cut6),
    ("07_平安の宴の鳥焼物", cut7), ("08_明治の屋台", cut8),
    ("09_縄文から弥生へ", cut9),
]

if __name__ == '__main__':
    import sys
    outdir = sys.argv[1] if len(sys.argv) > 1 else 'assets/ep1_mini'
    only = sys.argv[2:] or None
    os.makedirs(outdir, exist_ok=True)
    for name, fn in CUTS:
        if only and name.split('_')[0] not in only:
            continue
        im = fn(); pth = os.path.join(outdir, f"第01話_{name}.png")
        im.save(pth, optimize=True)
        print(f"{pth}  {im.size[0]}x{im.size[1]}  {os.path.getsize(pth)/1024:.0f}KB")
