# -*- coding: utf-8 -*-
"""第1話の挿絵9枚を、外部APIを使わずコードだけで描く。
限定パレットのシルエット＋暖色グラデーション＋粒子という画風で統一する。"""
import os, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageChops

W, H = 1920, 1080
S = 2                      # スーパーサンプリング倍率
RW, RH = W * S, H * S
SZ = (RW, RH)

# ---- パレット（全カット共通で使い回す） ----
NIGHT   = (20, 15, 20)
INK     = (26, 18, 18)
BROWN_D = (44, 27, 24)
BROWN   = (82, 48, 34)
AMBER   = (232, 144, 60)
AMBER_B = (255, 196, 107)
CREAM   = (255, 234, 196)
EMBER   = (222, 86, 44)
TEAL    = (38, 60, 66)
BLUE_D  = (30, 36, 62)

# ============================ 基本道具 ============================

def vgrad(stops, size=SZ):
    w, h = size
    ys = np.linspace(0, 1, h)
    pos = np.array([s[0] for s in stops], np.float32)
    cols = np.array([s[1] for s in stops], np.float32)
    out = np.empty((h, 3), np.float32)
    for c in range(3):
        out[:, c] = np.interp(ys, pos, cols[:, c])
    return Image.fromarray(np.repeat(out[:, None, :], w, 1).astype(np.uint8), 'RGB')


def hblend(a, b, p0=0.35, p1=0.75):
    """左画像aと右画像bを横方向になめらかに混ぜる"""
    w, h = a.size
    xs = np.linspace(0, 1, w)
    t = np.clip((xs - p0) / max(p1 - p0, 1e-6), 0, 1)
    t = t * t * (3 - 2 * t)
    m = np.repeat(t[None, :, None], h, 0)
    o = np.asarray(a, np.float32) * (1 - m) + np.asarray(b, np.float32) * m
    return Image.fromarray(o.astype(np.uint8), 'RGB')


def glow(cx, cy, radius, color, falloff=2.2, size=SZ):
    w, h = size
    q = 4
    sw, sh = w // q, h // q
    yy, xx = np.mgrid[0:sh, 0:sw].astype(np.float32)
    d = np.sqrt((xx - cx / q) ** 2 + (yy - cy / q) ** 2) / max(radius / q, 1.0)
    a = np.clip(1 - d, 0, 1) ** falloff
    arr = a[:, :, None] * np.array(color, np.float32)
    return Image.fromarray(arr.astype(np.uint8), 'RGB').resize((w, h), Image.BICUBIC)


def screen(base, layer, amt=1.0):
    b = np.asarray(base, np.float32) / 255.0
    l = np.asarray(layer, np.float32) / 255.0 * amt
    o = 1 - (1 - b) * (1 - np.clip(l, 0, 1))
    return Image.fromarray((np.clip(o, 0, 1) * 255).astype(np.uint8), 'RGB')


def newlayer(size=SZ):
    im = Image.new('RGBA', size, (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def over(base, layer):
    return Image.alpha_composite(base.convert('RGBA'), layer).convert('RGB')


def smoke(base, x0, y0, height, width, seed, color=(255, 248, 236),
          alpha=78, drift=0.0, n=150):
    rng = np.random.default_rng(seed)
    lay = Image.new('L', base.size, 0)
    d = ImageDraw.Draw(lay)
    for i in range(n):
        t = (i + 1) / n
        y = y0 - height * t
        x = (x0 + math.sin(t * 3.1 + seed * 0.7) * width * t * 1.3
             + drift * height * t + rng.normal(0, width * 0.06))
        r = width * (0.22 + 1.7 * t)
        a = int(alpha * (1 - t) ** 0.75 * min(1.0, t * 7))
        d.ellipse([x - r, y - r * 0.78, x + r, y + r * 0.78], fill=max(a, 0))
    lay = lay.filter(ImageFilter.GaussianBlur(width * 0.5))
    col = Image.new('RGB', base.size, color)
    out = base.copy()
    out.paste(col, (0, 0), lay)
    return out


def embers(base, box, seed, density=800, color=(255, 150, 60)):
    rng = np.random.default_rng(seed)
    lay = Image.new('L', base.size, 0)
    d = ImageDraw.Draw(lay)
    x0, y0, x1, y1 = box
    for _ in range(density):
        x = rng.uniform(x0, x1); y = rng.uniform(y0, y1)
        r = rng.uniform(1.5, 8.0) * S
        d.ellipse([x - r, y - r * 0.7, x + r, y + r * 0.7], fill=int(rng.uniform(70, 255)))
    lay = lay.filter(ImageFilter.GaussianBlur(2.5 * S))
    col = Image.new('RGB', base.size, color)
    out = base.copy()
    out.paste(col, (0, 0), lay)
    return out


def sparks(base, box, seed, n=70, color=(255, 210, 130)):
    rng = np.random.default_rng(seed)
    lay = Image.new('L', base.size, 0)
    d = ImageDraw.Draw(lay)
    x0, y0, x1, y1 = box
    for _ in range(n):
        x = rng.uniform(x0, x1); y = rng.uniform(y0, y1)
        r = rng.uniform(1.0, 3.2) * S
        d.ellipse([x - r, y - r, x + r, y + r], fill=int(rng.uniform(120, 255)))
    lay = lay.filter(ImageFilter.GaussianBlur(1.6 * S))
    col = Image.new('RGB', base.size, color)
    out = base.copy()
    out.paste(col, (0, 0), lay)
    return out


def paper(img, seed=0, amount=0.055):
    w, h = img.size
    rng = np.random.default_rng(seed)
    s = rng.normal(0.5, 0.26, (h // 18 + 2, w // 18 + 2)).astype(np.float32)
    t = Image.fromarray(np.clip(s * 255, 0, 255).astype(np.uint8), 'L').resize((w, h), Image.BICUBIC)
    a = np.asarray(t, np.float32) / 255.0
    m = 1 + (a - 0.5) * 2 * amount
    return Image.fromarray(np.clip(np.asarray(img, np.float32) * m[:, :, None], 0, 255).astype(np.uint8), 'RGB')


def bloom(img, thresh=170, blur=26, amt=0.52):
    arr = np.asarray(img, np.float32)
    lum = arr.mean(2)
    mask = np.clip((lum - thresh) / (255.0 - thresh), 0, 1)
    bi = Image.fromarray(np.clip(arr * mask[:, :, None], 0, 255).astype(np.uint8), 'RGB')
    bi = bi.filter(ImageFilter.GaussianBlur(blur))
    return Image.fromarray(np.clip(arr + np.asarray(bi, np.float32) * amt, 0, 255).astype(np.uint8), 'RGB')


def vignette(img, strength=0.5):
    w, h = img.size
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    cx, cy = w / 2, h / 2
    d = np.sqrt(((xx - cx) / cx) ** 2 + ((yy - cy) / cy) ** 2) / 1.4142
    m = 1 - strength * np.clip(d, 0, 1) ** 2.1
    return Image.fromarray(np.clip(np.asarray(img, np.float32) * m[:, :, None], 0, 255).astype(np.uint8), 'RGB')


def grain(img, amount=6.0, seed=0):
    rng = np.random.default_rng(seed)
    arr = np.asarray(img, np.float32)
    n = rng.normal(0, amount, arr.shape[:2])[:, :, None]
    return Image.fromarray(np.clip(arr + n, 0, 255).astype(np.uint8), 'RGB')


def finish(img, seed=0, vig=0.5, gr=5.5, soft=1.0):
    img = bloom(img)
    img = paper(img, seed)
    img = vignette(img, vig)
    img = img.resize((W, H), Image.LANCZOS)
    if soft:
        img = img.filter(ImageFilter.GaussianBlur(soft * 0.45))
        img = img.filter(ImageFilter.UnsharpMask(radius=2, percent=55, threshold=3))
    return grain(img, gr, seed)

# ============================ 人物・小物 ============================

def rim_layer(base, lay, rim_color=(255, 184, 96), lx=1.0, ly=-0.35, k=11, alpha=205, soft=2.2):
    a = lay.split()[3]
    sh = ImageChops.offset(a, int(round(-lx * k * S)), int(round(-ly * k * S)))
    rim = ImageChops.subtract(a, sh)
    if soft:
        rim = rim.filter(ImageFilter.GaussianBlur(soft * S))
    rim = rim.point(lambda v: int(v * alpha / 255))
    out = over(base, lay)
    out.paste(Image.new('RGB', base.size, rim_color), (0, 0), rim)
    return out


def rimmed(base, fn, rim_color=(255, 184, 96), lx=1.0, ly=-0.35, k=11, alpha=205, soft=2.2):
    """シルエットを描き、光の来る側のふちに細い光を入れる（セル画のリムライト）"""
    lay, d = newlayer(base.size)
    fn(d)
    a = lay.split()[3]
    sh = ImageChops.offset(a, int(round(-lx * k * S)), int(round(-ly * k * S)))
    rim = ImageChops.subtract(a, sh)
    if soft:
        rim = rim.filter(ImageFilter.GaussianBlur(soft * S))
    rim = rim.point(lambda v: int(v * alpha / 255))
    out = over(base, lay)
    out.paste(Image.new('RGB', base.size, rim_color), (0, 0), rim)
    return out


def limb(d, p0, p1, w, col):
    d.line([p0, p1], fill=col, width=int(w))
    for px, py in (p0, p1):
        d.ellipse([px - w / 2, py - w / 2, px + w / 2, py + w / 2], fill=col)


def figure(d, x, ybase, h, col, facing=1, arms='down', topknot=False,
           hat=False, robe=1.0, seated=False, cap=None, hair=True):
    """和装シルエット。肩を広く腰をしぼり、脚を出して「円錐」に見えないようにする。"""
    hr = h * 0.086
    if seated:
        hy = ybase - h * 0.70
        sy = hy + hr * 1.62
        sw = h * 0.195
        bw = h * 0.265
        d.polygon([(x - sw, sy), (x + sw, sy),
                   (x + bw, ybase - h * 0.035), (x - bw, ybase - h * 0.035)], fill=col)
        d.ellipse([x - bw, ybase - h * 0.105, x + bw, ybase + h * 0.02], fill=col)
        hem = ybase
    else:
        hy = ybase - h + hr
        sy = hy + hr * 1.70
        sw = h * 0.145
        ww = h * 0.112
        bw = h * 0.140 * robe
        hem = ybase - h * 0.090
        wy = sy + h * 0.255
        d.polygon([(x - sw, sy), (x + sw, sy), (x + ww, wy), (x + bw, hem),
                   (x - bw, hem), (x - ww, wy)], fill=col)
        for lx in (-h * 0.050, h * 0.050):
            limb(d, (x + lx, hem - h * 0.01), (x + lx, ybase - h * 0.020), h * 0.052, col)
            d.rounded_rectangle([x + lx - h * 0.034, ybase - h * 0.030,
                                 x + lx + h * 0.034 + facing * h * 0.030, ybase],
                                radius=h * 0.014, fill=col)
    d.rounded_rectangle([x - sw, sy - h * 0.030, x + sw, sy + h * 0.050],
                        radius=h * 0.030, fill=col)
    d.rectangle([x - hr * 0.30, hy + hr * 0.30, x + hr * 0.30, sy + 2], fill=col)
    d.ellipse([x - hr, hy - hr, x + hr, hy + hr], fill=col)
    if hair and not hat and not cap:
        d.ellipse([x - hr * 1.04 - facing * hr * 0.18, hy - hr * 1.10,
                   x + hr * 1.04 - facing * hr * 0.18, hy + hr * 0.38], fill=col)
    if topknot:
        d.ellipse([x - hr * 0.28 - facing * hr * 0.78, hy - hr * 0.96,
                   x + hr * 0.28 - facing * hr * 0.78, hy - hr * 0.30], fill=col)
    if hat:
        d.polygon([(x - hr * 2.1, hy - hr * 0.28), (x + hr * 2.1, hy - hr * 0.28),
                   (x + hr * 0.26, hy - hr * 1.95), (x - hr * 0.26, hy - hr * 1.95)], fill=col)
    if cap == 'eboshi':
        w0, w1 = hr * 0.60, hr * 0.40
        top = hy - hr * 2.55
        bxx = x - facing * hr * 0.40
        d.polygon([(x - w0, hy - hr * 0.55), (x + w0, hy - hr * 0.55),
                   (bxx + w1, top), (bxx - w1, top)], fill=col)
    aw = h * 0.052
    shy = sy + h * 0.020
    sx = x + facing * (sw - aw * 0.30)
    hand = (sx, shy + h * 0.28)
    if arms == 'down':
        elb = (sx + facing * h * 0.020, shy + h * 0.155)
        hand = (sx + facing * h * 0.010, shy + h * 0.295)
        limb(d, (sx, shy), elb, aw, col); limb(d, elb, hand, aw * 0.88, col)
    elif arms == 'fwd':
        elb = (sx + facing * h * 0.105, shy + h * 0.070)
        hand = (sx + facing * h * 0.225, shy + h * 0.045)
        limb(d, (sx, shy), elb, aw, col); limb(d, elb, hand, aw * 0.88, col)
    elif arms == 'up':
        elb = (sx + facing * h * 0.085, shy + h * 0.095)
        hand = (sx + facing * h * 0.120, shy - h * 0.095)
        limb(d, (sx, shy), elb, aw, col); limb(d, elb, hand, aw * 0.88, col)
    return hy, sy, hand

def lantern(base, cx, cy, rw, rh, body=(224, 70, 52), ribs=True):
    """赤提灯。発光つき。"""
    out = screen(base, glow(cx, cy, rh * 3.4, (150, 44, 28), 2.4))
    lay, d = newlayer()
    d.ellipse([cx - rw, cy - rh, cx + rw, cy + rh], fill=body + (255,))
    d.rectangle([cx - rw * 0.42, cy - rh - rh * 0.16, cx + rw * 0.42, cy - rh + rh * 0.05],
                fill=(40, 26, 22, 255))
    d.rectangle([cx - rw * 0.42, cy + rh - rh * 0.05, cx + rw * 0.42, cy + rh + rh * 0.16],
                fill=(40, 26, 22, 255))
    if ribs:
        for i in range(1, 7):
            yy = cy - rh + 2 * rh * i / 7.0
            k = math.sqrt(max(0.0, 1 - ((yy - cy) / rh) ** 2))
            d.line([(cx - rw * k, yy), (cx + rw * k, yy)], fill=(120, 30, 24, 150), width=int(2 * S))
    return over(out, lay)


def skewer(d, x0, y, length, col_stick, col_meat, chunks=5, th=None, meat=0.52, slope=0.0):
    th = th or 4.5 * S
    d.line([(x0, y), (x0 + length, y + slope)], fill=col_stick, width=int(th))
    span = length * meat
    cw = span / chunks
    for i in range(chunks):
        cx = x0 + length - span + cw * (i + .5)
        cy = y + slope * (cx - x0) / length
        rw, rh = cw * .37, cw * .345
        d.rounded_rectangle([cx - rw, cy - rh, cx + rw, cy + rh], radius=rh * .62, fill=col_meat)
    return x0 + length - span, cw


def skewer_lit(d, x0, y, length, chunks=5, meat=0.52, col=(255, 174, 84, 225), w=6, slope=0.0):
    """炭は下にあるので、ハイライトは肉の下側に入れる"""
    span = length * meat
    cw = span / chunks
    for i in range(chunks):
        cx = x0 + length - span + cw * (i + .5)
        cy = y + slope * (cx - x0) / length
        rw, rh = cw * .37, cw * .345
        d.arc([cx - rw, cy - rh, cx + rw, cy + rh], 20, 160, fill=col, width=int(w))


def yakitori(d, x0, y, length, chunks=5, slope=0.0, meat=0.80, th=6, seed=0, side='right',
             col_meat=(132, 76, 38, 255), col_char=(64, 36, 23, 255),
             col_stick=(176, 146, 104, 255)):
    """串に刺さった肉。少し不ぞろいにして、上側だけ焦がす。"""
    rng = np.random.default_rng(seed)
    d.line([(x0, y), (x0 + length, y + slope)], fill=col_stick, width=int(th))
    span = length * meat
    cw = span / chunks
    for i in range(chunks):
        cx = (x0 + cw * (i + .5)) if side == 'left' else (x0 + length - span + cw * (i + .5))
        cy = y + slope * (cx - x0) / length
        j = rng.uniform(.90, 1.08)
        rw, rh = cw * .40 * j, cw * .44 * j
        d.rounded_rectangle([cx - rw, cy - rh, cx + rw, cy + rh], radius=rw * .80, fill=col_meat)
        d.arc([cx - rw, cy - rh, cx + rw, cy + rh], 212, 328,
              fill=col_char, width=int(rh * .30))


def yakitori_lit(d, x0, y, length, chunks=5, slope=0.0, meat=0.80, seed=0,
                 col=(255, 186, 96, 230), w=7):
    rng = np.random.default_rng(seed)
    span = length * meat
    cw = span / chunks
    for i in range(chunks):
        cx = x0 + length - span + cw * (i + .5)
        cy = y + slope * (cx - x0) / length
        j = rng.uniform(.90, 1.08)
        rw, rh = cw * .40 * j, cw * .44 * j
        d.arc([cx - rw, cy - rh, cx + rw, cy + rh], 28, 152, fill=col, width=int(w))

def shaft(base, pts, color=(255, 226, 170), alpha=62, blur=26):
    lay = Image.new('L', base.size, 0)
    ImageDraw.Draw(lay).polygon(pts, fill=alpha)
    lay = lay.filter(ImageFilter.GaussianBlur(blur * S))
    out = base.copy(); out.paste(Image.new('RGB', base.size, color), (0, 0), lay)
    return out


def feather(d, bx, by, L, up, back, th, col, facing, arc=2.35):
    pts_t, pts_b = [], []
    n = 18
    for j in range(n + 1):
        t = j / n
        x = bx - facing * back * L * t
        y = by - up * L * math.sin(t * arc)
        w = th * L * (1 - t * .78)
        pts_t.append((x, y - w)); pts_b.append((x, y + w))
    d.polygon(pts_t + pts_b[::-1], fill=col)


def rooster(d, x, ybase, h, col, facing=1, crow=False):
    bw, bh = h * .56, h * .44
    cy = ybase - bh * .82
    for ax, up, back, th in ((.50, .26, 1.02, .105), (.42, .38, .82, .090), (.33, .46, .60, .074)):
        feather(d, x - facing * bw * .40, cy + bh * .12, h * ax, up, back, th, col, facing)
    d.ellipse([x - bw * .5, cy - bh * .5, x + bw * .5, cy + bh * .5], fill=col)
    d.ellipse([x - bw * .30, cy - bh * .46, x + bw * .34, cy + bh * .16], fill=col)
    nx, ny = x + facing * bw * .30, cy - bh * .22
    hx = nx + facing * h * (.15 if crow else .11)
    hy = ny - h * (.37 if crow else .28)
    d.line([(nx, ny), (hx, hy)], fill=col, width=int(h * .145))
    hr = h * .105
    d.ellipse([hx - hr, hy - hr, hx + hr, hy + hr], fill=col)
    for i in (-1, 0, 1):
        rr = hr * .46
        d.ellipse([hx - rr + i * rr * 1.05 - facing * rr * .2, hy - hr - rr * .95,
                   hx + rr + i * rr * 1.05 - facing * rr * .2, hy - hr + rr * .55], fill=col)
    if crow:
        d.polygon([(hx + facing * hr * .75, hy - hr * .34), (hx + facing * hr * 2.5, hy - hr * .72),
                   (hx + facing * hr * .80, hy + hr * .06)], fill=col)
        d.polygon([(hx + facing * hr * .75, hy + hr * .14), (hx + facing * hr * 2.2, hy + hr * .70),
                   (hx + facing * hr * .80, hy + hr * .52)], fill=col)
    else:
        d.polygon([(hx + facing * hr * .78, hy - hr * .15), (hx + facing * hr * 2.1, hy + hr * .10),
                   (hx + facing * hr * .78, hy + hr * .44)], fill=col)
    d.ellipse([hx + facing * hr * .10 - hr * .30, hy + hr * .48,
               hx + facing * hr * .10 + hr * .30, hy + hr * 1.42], fill=col)
    for lx in (x - h * .09, x + h * .09):
        d.line([(lx, cy + bh * .40), (lx, ybase)], fill=col, width=int(h * .050))
        d.line([(lx - facing * h * .035, ybase), (lx + facing * h * .10, ybase)],
               fill=col, width=int(h * .046))
    return hx, hy


def game_bird(d, x, y, L, col, facing=1):
    d.ellipse([x - L * .5, y - L * .30, x + L * .5, y + L * .30], fill=col)
    ax0, ax1 = sorted((x + facing * L * .32, x + facing * L * .62))
    d.ellipse([ax0, y - L * .48, ax1, y - L * .16], fill=col)
    d.polygon([(x - facing * L * .40, y - L * .08), (x - facing * L * .90, y - L * .34),
               (x - facing * L * .82, y + L * .08)], fill=col)


def hanging_bird(d, x, ytop, L, col):
    d.line([(x, ytop), (x, ytop + L * .20)], fill=col, width=int(3 * S))
    d.ellipse([x - L * .19, ytop + L * .18, x + L * .19, ytop + L * .76], fill=col)
    d.ellipse([x - L * .105, ytop + L * .66, x + L * .105, ytop + L * .98], fill=col)
    d.polygon([(x - L * .17, ytop + L * .38), (x - L * .40, ytop + L * .76),
               (x - L * .11, ytop + L * .68)], fill=col)


def glyph(d, kind, x, y, h, col):
    """詔に描かれた五畜。形をはっきり描き分ける。"""
    lw = int(5 * S)
    if kind == 'ox':
        d.rounded_rectangle([x - h * .50, y - h * .22, x + h * .26, y + h * .20],
                            radius=h * .13, fill=col)
        d.polygon([(x - h * .30, y - h * .22), (x + h * .02, y - h * .44),
                   (x + h * .20, y - h * .18)], fill=col)          # 盛り上がった肩
        d.ellipse([x + h * .20, y - h * .20, x + h * .62, y + h * .18], fill=col)
        d.arc([x + h * .14, y - h * .60, x + h * .48, y - h * .16], 190, 350, fill=col, width=lw)
        d.arc([x + h * .40, y - h * .60, x + h * .74, y - h * .16], 190, 350, fill=col, width=lw)
        for lx in (-.40, -.18, .04, .20):
            d.line([(x + h * lx, y + h * .14), (x + h * lx, y + h * .56)], fill=col, width=lw)
        d.line([(x - h * .50, y - h * .08), (x - h * .74, y + h * .34)], fill=col, width=lw)
    elif kind == 'horse':
        d.rounded_rectangle([x - h * .46, y - h * .20, x + h * .18, y + h * .10],
                            radius=h * .13, fill=col)
        d.polygon([(x + h * .06, y - h * .14), (x + h * .34, y - h * .70),
                   (x + h * .52, y - h * .66), (x + h * .28, y - h * .04)], fill=col)
        d.polygon([(x + h * .34, y - h * .70), (x + h * .62, y - h * .80),
                   (x + h * .66, y - h * .62), (x + h * .46, y - h * .58)], fill=col)
        d.polygon([(x + h * .36, y - h * .74), (x + h * .32, y - h * .90),
                   (x + h * .46, y - h * .70)], fill=col)
        d.polygon([(x + h * .18, y - h * .22), (x + h * .40, y - h * .70),
                   (x + h * .30, y - h * .72), (x + h * .08, y - h * .24)], fill=col)
        for lx in (-.36, -.18, .00, .14):
            d.line([(x + h * lx, y + h * .06), (x + h * lx, y + h * .60)], fill=col, width=lw)
        for px, py in ((-.36, .60), (-.18, .60), (.00, .60), (.14, .60)):
            d.line([(x + h * px, y + h * py), (x + h * (px + .07), y + h * py)], fill=col, width=lw)
        d.polygon([(x - h * .46, y - h * .14), (x - h * .84, y + h * .20),
                   (x - h * .72, y + h * .34), (x - h * .44, y + h * .02)], fill=col)
    elif kind == 'dog':
        d.rounded_rectangle([x - h * .34, y - h * .06, x + h * .20, y + h * .24],
                            radius=h * .12, fill=col)
        d.ellipse([x + h * .14, y - h * .32, x + h * .48, y + h * .04], fill=col)
        d.polygon([(x + h * .40, y - h * .20), (x + h * .56, y - h * .18),
                   (x + h * .46, y - h * .02)], fill=col)
        d.polygon([(x + h * .16, y - h * .26), (x + h * .10, y - h * .58),
                   (x + h * .32, y - h * .32)], fill=col)
        d.polygon([(x + h * .34, y - h * .28), (x + h * .40, y - h * .58),
                   (x + h * .46, y - h * .30)], fill=col)
        for lx in (-.26, -.08, .04, .14):
            d.line([(x + h * lx, y + h * .18), (x + h * lx, y + h * .56)], fill=col, width=lw)
        d.arc([x - h * .62, y - h * .44, x - h * .20, y + h * .06], 40, 250, fill=col, width=int(6 * S))
    elif kind == 'monkey':
        d.ellipse([x - h * .24, y - h * .14, x + h * .20, y + h * .38], fill=col)
        d.ellipse([x - h * .17, y - h * .54, x + h * .13, y - h * .14], fill=col)
        d.ellipse([x - h * .30, y - h * .52, x - h * .12, y - h * .32], fill=col)
        d.ellipse([x + h * .08, y - h * .52, x + h * .26, y - h * .32], fill=col)
        d.polygon([(x + h * .14, y + h * .10), (x + h * .60, y - h * .14),
                   (x + h * .78, y + h * .26), (x + h * .64, y + h * .30),
                   (x + h * .52, y + h * .02), (x + h * .16, y + h * .22)], fill=col)
        d.polygon([(x - h * .22, y - h * .04), (x - h * .44, y + h * .20),
                   (x - h * .32, y + h * .30), (x - h * .14, y + h * .12)], fill=col)
        for lx in (-.14, .08):
            d.line([(x + h * lx, y + h * .30), (x + h * lx, y + h * .58)], fill=col, width=lw)
    elif kind == 'rooster':
        rooster(d, x - h * .04, y + h * .54, h * .92, col, facing=1, crow=False)


# ============================ 9カット ============================

def cut1():
    """フック・現代の焼き鳥（客が一本を持ち上げる）"""
    img = vgrad([(0, (13, 10, 12)), (.32, (26, 17, 16)), (.52, (46, 26, 19)),
                 (.66, (104, 50, 23)), (.74, (84, 42, 22)), (.84, (34, 20, 16)), (1, (16, 11, 11))])
    lay, d = newlayer()
    for i in range(14):
        d.rectangle([120 + i * 270, 0, 270 + i * 270, RH * .56], fill=(9, 7, 9, 85))
    img = over(img, lay)
    img = lantern(img, RW * .128, RH * .150, 164, 214)
    lay, d = newlayer()
    d.rectangle([0, RH * .600, RW, RH * .628], fill=(56, 33, 22, 255))
    d.rectangle([0, RH * .628, RW, RH * .752], fill=(11, 8, 8, 255))
    img = over(img, lay)
    img = embers(img, (RW * .02, RH * .638, RW * .98, RH * .744), 11, 1900)
    img = screen(img, glow(RW * .44, RH * .692, RW * .62, (236, 110, 28), 1.8))
    img = screen(img, glow(RW * .44, RH * .692, RW * .30, (255, 176, 66), 2.2))

    def grill(d):
        for k, (yy, x0, ln) in enumerate(((.664, .030, .275), (.700, .345, .275), (.664, .655, .255))):
            yakitori(d, RW * x0, RH * yy, RW * ln, chunks=4, slope=-RH * .010, th=5 * S, seed=k,
                     col_meat=(20, 13, 12, 255), col_char=(13, 9, 9, 255),
                     col_stick=(28, 19, 15, 255))
    img = rimmed(img, grill, (255, 196, 116), lx=0.0, ly=-1.0, k=6, alpha=200, soft=1.3)
    lay, d = newlayer()
    d.rectangle([0, RH * .752, RW, RH * .800], fill=(96, 58, 33, 255))
    d.rectangle([0, RH * .800, RW, RH], fill=(16, 11, 11, 255))
    img = over(img, lay)
    img = screen(img, glow(RW * .44, RH * .770, RW * .55, (158, 70, 24), 2.4))
    # 客と、持ち上げた一本
    hx, hy_ = RW * .690, RH * .363

    def guest(d):
        figure(d, RW * .800, RH * 1.02, RH * .78, (12, 9, 10, 255), facing=-1, arms='up')
    img = rimmed(img, guest, (255, 176, 88), lx=-1.0, ly=-0.25, k=12, alpha=200)
    hero = Image.new('RGBA', SZ, (0, 0, 0, 0))
    dh = ImageDraw.Draw(hero)
    L = RW * .235
    yakitori(dh, hx - L, hy_, L, chunks=4, meat=.62, th=8 * S, seed=9, side='left',
             col_meat=(16, 11, 11, 255), col_char=(10, 7, 7, 255), col_stick=(34, 23, 18, 255))
    dh.ellipse([hx - 52, hy_ - 52, hx + 52, hy_ + 52], fill=(12, 9, 10, 255))
    hero = hero.rotate(-26, resample=Image.BICUBIC, center=(hx, hy_))
    img = rim_layer(img, hero, (255, 196, 110), lx=-0.9, ly=0.5, k=9, alpha=225, soft=1.5)
    for i, (x, w_) in enumerate(((.10, 56), (.28, 70), (.46, 62), (.62, 50))):
        img = smoke(img, RW * x, RH * .645, RH * .66, w_ * S, 20 + i, alpha=84, drift=.06)
    img = sparks(img, (RW * .03, RH * .52, RW * .78, RH * .74), 7, 110)
    return finish(img, 1, vig=.54)


def cut2():
    """1960年の食卓（鶏肉ひと切れ）"""
    img = vgrad([(0, (13, 11, 15)), (.5, (26, 20, 22)), (.72, (46, 32, 28)), (1, (22, 16, 16))])
    img = screen(img, glow(RW * .44, RH * .30, RW * .52, (150, 102, 48), 2.3))
    lay, d = newlayer()
    cx, cy = RW * .44, RH * .205
    d.line([(cx, 0), (cx, cy - 118)], fill=(28, 20, 20, 255), width=int(5 * S))
    d.polygon([(cx - 228, cy + 78), (cx + 228, cy + 78), (cx + 116, cy - 108), (cx - 116, cy - 108)],
              fill=(56, 35, 27, 255))
    img = over(img, lay)
    img = screen(img, glow(cx, cy + 88, 290, (255, 208, 132), 2.0))
    img = shaft(img, [(cx - 212, cy + 78), (cx + 212, cy + 78),
                      (cx + 980, RH), (cx - 960, RH)], (255, 212, 146), 44, 34)
    lay, d = newlayer()
    d.polygon([(0, RH * .740), (RW, RH * .712), (RW, RH), (0, RH)], fill=(76, 47, 32, 255))
    d.polygon([(0, RH * .740), (RW, RH * .712), (RW, RH * .742), (0, RH * .770)],
              fill=(116, 72, 45, 255))
    img = over(img, lay)

    def people(d):
        figure(d, RW * .075, RH * .805, RH * .30, (15, 12, 13, 255), facing=1, seated=True)
        figure(d, RW * .925, RH * .795, RH * .285, (15, 12, 13, 255), facing=-1, seated=True)
        figure(d, RW * .845, RH * .790, RH * .215, (15, 12, 13, 255), facing=-1, seated=True)
    img = rimmed(img, people, (236, 168, 92), lx=-0.2, ly=-1.0, k=7, alpha=150)

    def bowl(d, bx, by, r, body=(208, 192, 168, 255), rim=(244, 238, 226, 255)):
        d.polygon([(bx - r, by - r * .34), (bx + r, by - r * .34),
                   (bx + r * .50, by + r * .40), (bx - r * .50, by + r * .40)], fill=body)
        d.ellipse([bx - r, by - r * .52, bx + r, by - r * .16], fill=rim)
        d.ellipse([bx - r * .84, by - r * .46, bx + r * .84, by - r * .22], fill=(246, 242, 232, 255))
        d.ellipse([bx - r * .46, by + r * .30, bx + r * .46, by + r * .52], fill=(176, 162, 142, 255))

    lay, d = newlayer()
    px, py = RW * .468, RH * .826
    d.ellipse([px - 310, py - 88, px + 310, py + 88], fill=(230, 214, 188, 255))
    d.ellipse([px - 258, py - 70, px + 258, py + 70], fill=(204, 186, 158, 255))
    d.rounded_rectangle([px - 108, py - 54, px + 86, py + 42], radius=42, fill=(142, 86, 44, 255))
    d.ellipse([px + 54, py - 36, px + 128, py + 16], fill=(152, 94, 48, 255))
    d.line([(px + 104, py - 10), (px + 168, py - 26)], fill=(226, 214, 190, 255), width=int(13 * S))
    d.ellipse([px + 158, py - 40, px + 194, py - 12], fill=(230, 220, 198, 255))
    d.arc([px - 108, py - 58, px + 86, py + 30], 20, 160, fill=(230, 162, 86, 255), width=int(8 * S))
    bowl(d, RW * .205, RH * .870, 205)
    bowl(d, RW * .722, RH * .858, 196)
    d.rounded_rectangle([RW * .845, RH * .922, RW * .952, RH * .934], radius=8,
                        fill=(198, 162, 114, 255))
    d.rounded_rectangle([RW * .845, RH * .944, RW * .952, RH * .956], radius=8,
                        fill=(198, 162, 114, 255))
    d.rounded_rectangle([RW * .832, RH * .916, RW * .856, RH * .962], radius=10,
                        fill=(96, 62, 42, 255))
    img = over(img, lay)
    return finish(img, 2, vig=.58)


def cut3():
    """江戸の料理 ―― 野鳥は焼く／鶏は炒る（二分割）"""
    img = vgrad([(0, (18, 14, 16)), (.55, (36, 24, 21)), (1, (21, 15, 13))])
    img = screen(img, glow(RW * .235, RH * .68, RW * .34, (196, 88, 26), 2.0))
    img = screen(img, glow(RW * .765, RH * .70, RW * .36, (198, 112, 40), 1.9))
    lay, d = newlayer()
    for x in (RW * .05, RW * .95):
        d.rectangle([x - 28, 0, x + 28, RH], fill=(12, 9, 10, 130))
    d.polygon([(0, RH * .805), (RW, RH * .805), (RW, RH), (0, RH)], fill=(40, 26, 21, 255))
    img = over(img, lay)
    # 左：炭で小鳥を焼く
    lay, d = newlayer()
    d.rounded_rectangle([RW * .075, RH * .700, RW * .420, RH * .840], radius=22, fill=(19, 13, 12, 255))
    d.rounded_rectangle([RW * .075, RH * .700, RW * .420, RH * .722], radius=12, fill=(58, 36, 25, 255))
    img = over(img, lay)
    img = embers(img, (RW * .088, RH * .722, RW * .408, RH * .830), 31, 760)
    img = screen(img, glow(RW * .245, RH * .775, RW * .22, (220, 96, 28), 2.1))

    def lcook(d):
        figure(d, RW * .150, RH * .840, RH * .50, (14, 11, 12, 255), facing=1,
               arms='fwd', topknot=True)
        d.line([(RW * .205, RH * .600), (RW * .382, RH * .664)], fill=(214, 182, 134, 255),
               width=int(7 * S))
        game_bird(d, RW * .332, RH * .644, 152, (58, 34, 24, 255), facing=1)
    img = rimmed(img, lcook, (255, 162, 72), lx=1.0, ly=.3, k=9, alpha=185)
    lay, d = newlayer()
    d.arc([RW * .332 - 76, RH * .644 - 46, RW * .332 + 76, RH * .644 + 46], 20, 160,
          fill=(255, 176, 86, 235), width=int(7 * S))
    img = over(img, lay)
    img = smoke(img, RW * .25, RH * .69, RH * .50, 44 * S, 33, alpha=56)
    # 右：鉄鍋で鶏を炒る
    lay, d = newlayer()
    d.polygon([(RW * .600, RH * .850), (RW * .930, RH * .850),
               (RW * .898, RH * .918), (RW * .632, RH * .918)], fill=(25, 17, 15, 255))
    img = over(img, lay)
    img = embers(img, (RW * .640, RH * .856, RW * .890, RH * .912), 35, 520)
    img = screen(img, glow(RW * .765, RH * .855, RW * .20, (226, 100, 28), 2.0))
    lay, d = newlayer()
    for i, (dx, hh) in enumerate(((-.036, .048), (.004, .060), (.040, .042))):
        px = RW * (.765 + dx)
        d.polygon([(px - 24, RH * .858), (px, RH * (.858 - hh)), (px + 24, RH * .858)],
                  fill=(255, 186 - i * 16, 90, 225))
    img = over(img, lay)

    def pot(d):
        cxp, cyp = RW * .765, RH * .778
        d.ellipse([cxp - 300, cyp - 170, cxp + 300, cyp + 136], fill=(28, 24, 26, 255))
        d.arc([cxp - 362, cyp - 236, cxp + 362, cyp + 18], 196, 344, fill=(30, 26, 28, 255),
              width=int(11 * S))
        d.ellipse([cxp - 300, cyp - 214, cxp + 300, cyp - 112], fill=(46, 40, 42, 255))
    img = rimmed(img, pot, (255, 158, 70), lx=-0.3, ly=1.0, k=10, alpha=185)
    lay, d = newlayer()
    cxp, cyp = RW * .765, RH * .778
    d.ellipse([cxp - 262, cyp - 202, cxp + 262, cyp - 124], fill=(126, 76, 40, 255))
    for ox, orr in ((-.062, 54), (-.004, 62), (.054, 50), (.024, 40)):
        d.ellipse([cxp + RW * ox - orr, cyp - 186 - orr * .42,
                   cxp + RW * ox + orr, cyp - 186 + orr * .42], fill=(190, 128, 66, 255))
    for ox, orr in ((-.030, 18), (.016, 14), (.044, 20)):
        d.ellipse([cxp + RW * ox - orr, cyp - 206 - orr * .5,
                   cxp + RW * ox + orr, cyp - 206 + orr * .5], fill=(226, 180, 116, 220))
    img = over(img, lay)
    img = smoke(img, RW * .745, RH * .648, RH * .46, 62 * S, 36, color=(248, 240, 228), alpha=72)
    img = smoke(img, RW * .800, RH * .650, RH * .40, 48 * S, 38, color=(248, 240, 228), alpha=58)
    # 仕切り
    lay, d = newlayer()
    d.rectangle([RW * .486, 0, RW * .514, RH], fill=(10, 8, 9, 245))
    d.rectangle([RW * .4985, 0, RW * .5015, RH], fill=(232, 208, 168, 115))
    img = over(img, lay)
    return finish(img, 3, vig=.55)


def cut4():
    """明治の鳥屋（夕暮れ・高い値札）"""
    img = vgrad([(0, (34, 40, 74)), (.30, (94, 70, 92)), (.52, (188, 110, 84)),
                 (.64, (242, 172, 106)), (.72, (136, 88, 66)), (1, (32, 23, 23))])
    img = screen(img, glow(RW * .16, RH * .62, RW * .58, (182, 106, 48), 2.1))
    lay, d = newlayer()
    for x0, w_, h_ in ((-.02, .22, .50), (.19, .16, .56), (.34, .13, .46),
                       (.86, .20, .53), (.74, .14, .44)):
        ytop = RH * (1 - h_) * .92 + RH * .10
        d.rectangle([RW * x0, ytop, RW * (x0 + w_), RH * .70], fill=(25, 19, 26, 255))
        d.polygon([(RW * x0 - 24, ytop), (RW * (x0 + w_) + 24, ytop),
                   (RW * (x0 + w_ * .5), ytop - RH * .035)], fill=(21, 16, 22, 255))
    img = over(img, lay)
    lay, d = newlayer()
    sx0, sx1 = RW * .40, RW * .84
    d.rectangle([sx0, RH * .33, sx1, RH * .90], fill=(42, 28, 24, 255))
    d.polygon([(sx0 - 70, RH * .33), (sx1 + 70, RH * .33),
               (sx1 + 20, RH * .255), (sx0 - 20, RH * .255)], fill=(29, 20, 18, 255))
    d.rectangle([sx0 + 40, RH * .40, sx1 - 40, RH * .745], fill=(100, 58, 33, 255))
    img = over(img, lay)
    img = screen(img, glow((sx0 + sx1) / 2, RH * .58, RW * .23, (182, 106, 46), 2.2))
    lay, d = newlayer()
    d.rectangle([sx0 + 40, RH * .345, sx1 - 40, RH * .437], fill=(152, 44, 36, 255))
    for i in range(5):
        xx = sx0 + 62 + i * (sx1 - sx0 - 124) / 4
        d.line([(xx, RH * .345), (xx, RH * .437)], fill=(108, 31, 26, 210), width=int(4 * S))
    for i in range(6):
        hanging_bird(d, sx0 + 126 + i * (sx1 - sx0 - 252) / 5, RH * .437, 318, (33, 22, 19, 255))
    d.rectangle([sx1 - 236, RH * .600, sx1 - 62, RH * .702], fill=(244, 232, 202, 255))
    d.line([(sx1 - 212, RH * .632), (sx1 - 86, RH * .632)], fill=(58, 38, 29, 255), width=int(7 * S))
    d.line([(sx1 - 212, RH * .660), (sx1 - 124, RH * .660)], fill=(58, 38, 29, 255), width=int(7 * S))
    d.line([(sx1 - 212, RH * .684), (sx1 - 150, RH * .684)], fill=(170, 46, 36, 255), width=int(8 * S))
    img = over(img, lay)
    img = lantern(img, sx0 - 12, RH * .400, 94, 126)
    lay, d = newlayer()
    d.rectangle([0, RH * .895, RW, RH], fill=(21, 15, 16, 255))
    img = over(img, lay)

    def passers(d):
        figure(d, RW * .213, RH * .968, RH * .56, (11, 9, 10, 255), facing=1, arms='down', hat=True)
        figure(d, RW * .133, RH * .958, RH * .395, (11, 9, 10, 255), facing=1, arms='down')
    img = rimmed(img, passers, (252, 182, 110), lx=1.0, ly=-0.25, k=9, alpha=190)
    return finish(img, 4, vig=.5)


def cut5():
    """675年の禁令（飛鳥の宮・五畜の詔）"""
    img = vgrad([(0, (16, 13, 14)), (.45, (35, 25, 22)), (.80, (55, 38, 28)), (1, (24, 17, 15))])
    lay, d = newlayer()
    for i, x in enumerate((.03, .22, .415, .78, .955)):
        w_ = 110 if i in (0, 4) else 92
        d.rectangle([RW * x - w_, 0, RW * x + w_, RH * .92], fill=(27, 18, 17, 255))
        d.rectangle([RW * x - w_ - 26, RH * .10, RW * x + w_ + 26, RH * .145], fill=(21, 14, 13, 255))
    d.rectangle([0, 0, RW, RH * .085], fill=(17, 12, 12, 255))
    d.polygon([(0, RH * .885), (RW, RH * .885), (RW, RH), (0, RH)], fill=(46, 31, 24, 255))
    for i in range(9):
        d.line([(0, RH * (.895 + i * .012)), (RW, RH * (.893 + i * .012))],
               fill=(30, 20, 17, 160), width=int(3 * S))
    img = over(img, lay)
    img = shaft(img, [(RW * 1.02, RH * .02), (RW * 1.02, RH * .30),
                      (RW * .30, RH * .95), (RW * .02, RH * .95)], (255, 224, 164), 40, 30)
    img = screen(img, glow(RW * .82, RH * .28, RW * .46, (164, 112, 50), 2.3))
    ry, rh_ = RH * .545, 182
    rx0, rx1 = RW * .335, RW * .905

    def official(d):
        figure(d, RW * .238, RH * .885, RH * .62, (14, 11, 12, 255), facing=1,
               arms='fwd', topknot=True, robe=1.30)
    img = rimmed(img, official, (250, 196, 118), lx=1.0, ly=-0.2, k=10, alpha=195)
    lay, d = newlayer()
    d.polygon([(rx0, ry - rh_), (rx1, ry - rh_ * 1.10), (rx1, ry + rh_ * 1.10), (rx0, ry + rh_)],
              fill=(216, 200, 166, 255))
    d.polygon([(rx0, ry - rh_), (rx1, ry - rh_ * 1.10), (rx1, ry - rh_ * .90), (rx0, ry - rh_ * .82)],
              fill=(186, 168, 136, 255))
    d.polygon([(rx0, ry + rh_ * .86), (rx1, ry + rh_ * .94), (rx1, ry + rh_ * 1.10),
               (rx0, ry + rh_)], fill=(196, 178, 146, 255))
    d.rounded_rectangle([rx1 - 20, ry - rh_ * 1.28, rx1 + 56, ry + rh_ * 1.28], radius=36,
                        fill=(70, 44, 30, 255))
    d.rounded_rectangle([rx0 - 58, ry - rh_ * 1.16, rx0 + 18, ry + rh_ * 1.16], radius=36,
                        fill=(70, 44, 30, 255))
    img = over(img, lay)
    lay, d = newlayer()
    for i, k in enumerate(('ox', 'horse', 'dog', 'monkey', 'rooster')):
        gx = rx0 + 148 + i * (rx1 - rx0 - 256) / 4
        gy = ry + (gx - rx0) / (rx1 - rx0) * (-rh_ * .08)
        glyph(d, k, gx, gy, 148, (46, 31, 25, 255))
    img = over(img, lay)
    lay, d = newlayer()
    gx = rx0 + 148 + 4 * (rx1 - rx0 - 256) / 4
    d.ellipse([gx - 186, ry - 232, gx + 186, ry + 150], outline=(186, 52, 40, 225), width=int(9 * S))
    img = over(img, lay)
    return finish(img, 5, vig=.56)


def cut6():
    """朝を呼ぶ鶏（夜明け・神の鳥）"""
    img = vgrad([(0, (26, 38, 78)), (.22, (62, 70, 112)), (.40, (152, 104, 112)),
                 (.52, (238, 158, 96)), (.60, (255, 212, 136)), (.63, (236, 176, 104)),
                 (.78, (104, 86, 74)), (1, (36, 30, 28))])
    img = screen(img, glow(RW * .66, RH * .615, RW * .54, (255, 178, 80), 2.4))
    lay, d = newlayer()
    d.polygon([(0, RH * .615), (RW * .18, RH * .455), (RW * .40, RH * .600),
               (RW * .58, RH * .500), (RW * .80, RH * .615), (RW, RH * .540),
               (RW, RH * .640), (0, RH * .640)], fill=(80, 72, 98, 255))
    d.polygon([(0, RH * .640), (RW * .26, RH * .545), (RW * .52, RH * .632),
               (RW * .74, RH * .560), (RW, RH * .648), (RW, RH * .678), (0, RH * .678)],
              fill=(52, 46, 70, 255))
    d.rectangle([0, RH * .672, RW, RH * .790], fill=(186, 146, 116, 255))
    img = over(img, lay)
    img = screen(img, glow(RW * .66, RH * .730, RW * .36, (212, 144, 62), 2.1))
    lay, d = newlayer()
    for i in range(14):
        yy = RH * (.692 + i * .0068)
        d.line([(RW * .30, yy), (RW, yy)], fill=(248, 208, 152, 40), width=int(3 * S))
    for i in range(26):
        xx = RW * (i / 26.0)
        d.line([(xx, RH * .686), (xx + RW * .02, RH * .788)], fill=(40, 40, 56, 62), width=int(4 * S))
    d.rectangle([0, RH * .786, RW, RH], fill=(33, 27, 27, 255))
    img = over(img, lay)
    fy = RH * .760

    def fence(d):
        for i in range(7):
            px = RW * (.03 + i * .158)
            d.rectangle([px - 24, fy - 150, px + 24, RH * .905], fill=(23, 18, 18, 255))
        d.rectangle([0, fy - 40, RW, fy - 4], fill=(23, 18, 18, 255))
        d.rectangle([0, fy + 66, RW, fy + 100], fill=(23, 18, 18, 255))
    img = rimmed(img, fence, (255, 206, 136), lx=1.0, ly=-0.5, k=6, alpha=150)

    def bird(d):
        rooster(d, RW * .345, fy - 36, RH * .305, (15, 12, 13, 255), facing=1, crow=True)
    img = rimmed(img, bird, (255, 198, 118), lx=1.0, ly=-0.35, k=10, alpha=215)
    lay, d = newlayer()
    for i in range(4):
        d.line([(RW * (.432 + i * .019), RH * .448 - i * 15),
                (RW * (.462 + i * .021), RH * .441 - i * 15)],
               fill=(255, 228, 174, 125), width=int(5 * S))
    img = over(img, lay)
    return finish(img, 6, vig=.42)


def cut7():
    """平安の宴の鳥焼物"""
    img = vgrad([(0, (18, 15, 20)), (.42, (35, 26, 27)), (.78, (60, 40, 31)), (1, (26, 18, 17))])
    lay, d = newlayer()
    for x in (.055, .30, .70, .945):
        d.rectangle([RW * x - 78, 0, RW * x + 78, RH * .88], fill=(26, 19, 20, 255))
    d.rectangle([0, 0, RW, RH * .075], fill=(20, 14, 15, 255))
    d.rectangle([RW * .34, RH * .10, RW * .66, RH * .58], fill=(38, 28, 27, 255))
    for i in range(5):
        d.line([(RW * .34, RH * (.10 + i * .120)), (RW * .66, RH * (.10 + i * .120))],
               fill=(76, 55, 46, 190), width=int(5 * S))
    for i in range(4):
        d.line([(RW * (.34 + i * .107), RH * .10), (RW * (.34 + i * .107), RH * .58)],
               fill=(76, 55, 46, 190), width=int(5 * S))
    d.polygon([(0, RH * .80), (RW, RH * .80), (RW, RH), (0, RH)], fill=(54, 35, 27, 255))
    img = over(img, lay)
    for cx in (.125, .875):
        img = screen(img, glow(RW * cx, RH * .60, RW * .32, (198, 130, 48), 2.2))
    img = screen(img, glow(RW * .5, RH * .86, RW * .48, (152, 94, 40), 2.2))
    lay, d = newlayer()
    for cx in (.125, .875):
        px, py = RW * cx, RH * .62
        d.rectangle([px - 22, py, px + 22, RH * .85], fill=(33, 23, 21, 255))
        d.ellipse([px - 112, RH * .838, px + 112, RH * .886], fill=(33, 23, 21, 255))
        d.rectangle([px - 34, py - 82, px + 34, py], fill=(238, 228, 206, 255))
        d.polygon([(px, py - 196), (px + 30, py - 112), (px - 30, py - 112)], fill=(255, 208, 122, 255))
    img = over(img, lay)

    def nobles(d):
        for fx, fh, fc in ((.265, .300, 1), (.50, .322, 1), (.735, .300, -1)):
            figure(d, RW * fx, RH * .845, RH * fh, (16, 13, 14, 255),
                   facing=fc, seated=True, cap='eboshi')
    img = rimmed(img, nobles, (250, 180, 96), lx=1.0, ly=-0.3, k=9, alpha=175)
    lay, d = newlayer()
    for i, tx in enumerate((.150, .385, .620, .855)):
        px, py = RW * tx, RH * .918
        d.polygon([(px - 212, py - 58), (px + 212, py - 58), (px + 252, py + 52), (px - 252, py + 52)],
                  fill=(126, 28, 25, 255))
        d.polygon([(px - 212, py - 58), (px + 212, py - 58), (px + 220, py - 40), (px - 220, py - 40)],
                  fill=(180, 54, 39, 255))
        game_bird(d, px, py - 100, 232, (66, 39, 26, 255), facing=1 if i % 2 == 0 else -1)
        d.arc([px - 116, py - 100 - 70, px + 116, py - 100 + 70], 20, 160,
              fill=(252, 174, 88, 225), width=int(7 * S))
    img = over(img, lay)
    return finish(img, 7, vig=.56)


def cut8():
    """明治の屋台（夜・ガス灯・立ち食い）"""
    img = vgrad([(0, (14, 16, 32)), (.34, (26, 24, 38)), (.62, (50, 35, 34)), (1, (20, 15, 16))])
    lay, d = newlayer()
    for x0, w_, t in ((-.02, .20, .34), (.17, .15, .42), (.31, .12, .30), (.88, .18, .40)):
        d.rectangle([RW * x0, RH * t, RW * (x0 + w_), RH * .80], fill=(18, 15, 22, 255))
        for r in range(3):
            for c in range(2):
                bx = RW * (x0 + .025) + c * RW * w_ * .45
                d.rectangle([bx, RH * (t + .05 + r * .085), bx + RW * w_ * .28,
                             RH * (t + .105 + r * .085)], fill=(142, 98, 44, 125))
    d.rectangle([0, RH * .795, RW, RH], fill=(28, 21, 22, 255))
    img = over(img, lay)
    lay, d = newlayer()
    gx = RW * .112
    d.rectangle([gx - 16, RH * .21, gx + 16, RH * .86], fill=(22, 18, 20, 255))
    d.ellipse([gx - 70, RH * .858, gx + 70, RH * .894], fill=(22, 18, 20, 255))
    d.polygon([(gx - 62, RH * .215), (gx + 62, RH * .215), (gx + 40, RH * .145), (gx - 40, RH * .145)],
              fill=(26, 21, 22, 255))
    d.polygon([(gx - 48, RH * .145), (gx + 48, RH * .145), (gx, RH * .092)], fill=(22, 18, 20, 255))
    img = over(img, lay)
    img = screen(img, glow(gx, RH * .185, RW * .20, (238, 198, 122), 2.2))
    ax0, ax1 = RW * .36, RW * .915
    lay, d = newlayer()
    d.polygon([(ax0 - 96, RH * .350), (ax1 + 96, RH * .350), (ax1 + 20, RH * .262), (ax0 + 20, RH * .262)],
              fill=(36, 25, 22, 255))
    for px in (ax0 + 26, ax1 - 6):
        d.rectangle([px - 18, RH * .350, px + 18, RH * .890], fill=(31, 22, 20, 255))
    img = over(img, lay)
    img = screen(img, glow((ax0 + ax1) / 2, RH * .650, RW * .30, (216, 100, 30), 2.0))

    def vendor(d):
        figure(d, RW * .520, RH * .815, RH * .50, (14, 11, 12, 255), facing=-1,
               arms='fwd', topknot=True)
    img = rimmed(img, vendor, (255, 170, 80), lx=-1.0, ly=0.3, k=9, alpha=195)
    lay, d = newlayer()
    d.rectangle([ax0 + 56, RH * .618, ax1 - 48, RH * .712], fill=(20, 14, 13, 255))
    img = over(img, lay)
    img = embers(img, (ax0 + 68, RH * .626, ax1 - 60, RH * .706), 81, 820)
    img = screen(img, glow((ax0 + ax1) / 2, RH * .666, RW * .22, (224, 104, 28), 2.1))

    def sticks(d):
        for i in range(4):
            skewer(d, ax0 + 86 + i * 232, RH * (.636 + i * .011), 430, (208, 176, 126, 255),
                   (64, 38, 26, 255), chunks=4, th=5 * S)
    img = rimmed(img, sticks, (255, 168, 78), lx=0, ly=1, k=6, alpha=160, soft=1.4)
    lay, d = newlayer()
    for i in range(4):
        skewer_lit(d, ax0 + 86 + i * 232, RH * (.636 + i * .011), 430, chunks=4, w=6 * S)
    img = over(img, lay)
    lay, d = newlayer()
    d.rectangle([ax0 - 36, RH * .722, ax1 + 36, RH * .780], fill=(104, 62, 35, 255))
    d.rectangle([ax0 - 36, RH * .780, ax1 + 36, RH * .892], fill=(38, 26, 22, 255))
    for i in range(7):
        d.line([(ax0 - 20 + i * (ax1 - ax0) / 6.5, RH * .782),
                (ax0 - 20 + i * (ax1 - ax0) / 6.5, RH * .890)], fill=(26, 18, 16, 210), width=int(4 * S))
    img = over(img, lay)
    img = lantern(img, ax1 - 110, RH * .432, 112, 146)

    def guest(d):
        hy, sy, (ex, ey) = figure(d, RW * .252, RH * .968, RH * .605, (12, 10, 11, 255),
                                  facing=1, arms='up')
        d.ellipse([ex - 34, ey - 50, ex + 34, ey + 16], fill=(12, 10, 11, 255))
    img = rimmed(img, guest, (255, 176, 92), lx=1.0, ly=-0.2, k=10, alpha=195)
    for i, (x, w_) in enumerate(((.46, 52), (.62, 58), (.78, 46))):
        img = smoke(img, RW * x, RH * .622, RH * .56, w_ * S, 90 + i, alpha=70, drift=-.04)
    img = sparks(img, (ax0, RH * .53, ax1, RH * .70), 82, 62)
    return finish(img, 8, vig=.5)


def cut9():
    """縄文のたき火から、弥生の舟へ（締め）"""
    left = vgrad([(0, (30, 30, 62)), (.30, (74, 58, 82)), (.50, (168, 96, 78)),
                  (.585, (226, 144, 86)), (.62, (118, 76, 70)), (1, (26, 20, 22))])
    right = vgrad([(0, (54, 72, 112)), (.28, (126, 124, 142)), (.48, (236, 180, 120)),
                   (.585, (255, 226, 164)), (.62, (148, 122, 102)), (1, (30, 26, 26))])
    img = hblend(left, right, .30, .80)
    img = screen(img, glow(RW * .80, RH * .60, RW * .46, (255, 198, 110), 2.5))
    sea = hblend(vgrad([(0, (58, 54, 78)), (1, (34, 30, 44))]),
                 vgrad([(0, (176, 150, 128)), (1, (74, 64, 66))]), .25, .85)
    m = Image.new('L', SZ, 0)
    ImageDraw.Draw(m).rectangle([0, RH * .600, RW, RH * .792], fill=255)
    img.paste(sea, (0, 0), m)
    lay, d = newlayer()
    d.polygon([(RW * .52, RH * .575), (RW * .72, RH * .503), (RW * .88, RH * .578),
               (RW, RH * .540), (RW, RH * .604), (RW * .52, RH * .604)], fill=(70, 62, 86, 255))
    img = over(img, lay)
    img = screen(img, glow(RW * .80, RH * .70, RW * .26, (232, 162, 76), 2.1))
    lay, d = newlayer()
    for i in range(16):
        yy = RH * (.620 + i * .0096)
        w_ = RW * (.07 + i * .013)
        d.line([(RW * .80 - w_ * .5, yy), (RW * .80 + w_ * .5, yy)],
               fill=(255, 224, 168, 70), width=int(4 * S))
    img = over(img, lay)
    bx, by = RW * .775, RH * .690

    def boat(d):
        d.polygon([(bx - 232, by - 30), (bx + 232, by - 30), (bx + 170, by + 36), (bx - 170, by + 36)],
                  fill=(26, 22, 26, 255))
        d.line([(bx - 252, by - 34), (bx + 252, by - 34)], fill=(26, 22, 26, 255), width=int(9 * S))
        d.rectangle([bx - 10, by - 192, bx + 10, by - 30], fill=(26, 22, 26, 255))
        for i in range(3):
            d.polygon([(bx - 62 - i * 34, by - 34), (bx - 38 - i * 34, by - 132),
                       (bx - 16 - i * 34, by - 34)], fill=(26, 22, 26, 255))
        figure(d, bx + 86, by - 30, RH * .118, (26, 22, 26, 255), facing=1, arms='fwd')
        rooster(d, bx + 198, by - 34, RH * .086, (26, 22, 26, 255), facing=1, crow=True)
    img = rimmed(img, boat, (255, 214, 150), lx=0.6, ly=-0.8, k=5, alpha=165, soft=1.5)
    lay, d = newlayer()
    d.polygon([(0, RH * .735), (RW * .18, RH * .698), (RW * .34, RH * .772),
               (RW * .47, RH * .824), (RW * .31, RH), (0, RH)], fill=(24, 19, 20, 255))
    d.polygon([(0, RH * .802), (RW * .23, RH * .790), (RW * .45, RH * .866), (RW * .51, RH), (0, RH)],
              fill=(17, 13, 14, 255))
    img = over(img, lay)
    img = screen(img, glow(RW * .215, RH * .845, RW * .30, (228, 110, 34), 2.0))
    img = embers(img, (RW * .140, RH * .832, RW * .292, RH * .886), 95, 440)
    lay, d = newlayer()
    for i, (dx, hh) in enumerate(((-.034, .095), (.010, .118), (.046, .082))):
        px = RW * (.215 + dx)
        d.polygon([(px - 30, RH * .868), (px, RH * (.868 - hh)), (px + 30, RH * .868)],
                  fill=(255, 192 - i * 18, 94, 235))
    img = over(img, lay)

    def shore(d):
        d.line([(RW * .168, RH * .912), (RW * .292, RH * .816)], fill=(34, 24, 22, 255), width=int(12 * S))
        d.line([(RW * .292, RH * .912), (RW * .168, RH * .816)], fill=(34, 24, 22, 255), width=int(12 * S))
        d.line([(RW * .140, RH * .756), (RW * .310, RH * .800)], fill=(196, 164, 118, 255), width=int(8 * S))
        game_bird(d, RW * .255, RH * .782, 180, (24, 19, 19, 255), facing=1)
        figure(d, RW * .068, RH * .958, RH * .46, (14, 11, 12, 255), facing=1, arms='fwd')
    img = rimmed(img, shore, (255, 162, 74), lx=1.0, ly=0.35, k=10, alpha=200)
    img = smoke(img, RW * .215, RH * .838, RH * .60, 50 * S, 97, alpha=58, drift=.06)
    img = sparks(img, (RW * .13, RH * .70, RW * .31, RH * .86), 96, 80)
    return finish(img, 9, vig=.48)


CUTS = [
    ("01_フック_現代の焼き鳥", cut1),
    ("02_1960年の食卓", cut2),
    ("03_江戸_野鳥は焼く鶏は炒る", cut3),
    ("04_明治の鳥屋", cut4),
    ("05_675年の禁令", cut5),
    ("06_朝を呼ぶ鶏", cut6),
    ("07_平安の宴の鳥焼物", cut7),
    ("08_明治の屋台", cut8),
    ("09_縄文から弥生へ", cut9),
]

if __name__ == '__main__':
    import sys
    outdir = sys.argv[1] if len(sys.argv) > 1 else 'assets/ep1'
    only = sys.argv[2:] or None
    os.makedirs(outdir, exist_ok=True)
    for name, fn in CUTS:
        if only and name.split('_')[0] not in only:
            continue
        im = fn()
        p = os.path.join(outdir, f"第01話_{name}.png")
        im.save(p, optimize=True)
        print(f"{p}  {im.size[0]}x{im.size[1]}  {os.path.getsize(p)/1024:.0f}KB")
