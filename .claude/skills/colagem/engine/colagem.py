"""
COLAGEM ENGINE - estilo colagem de papel (Vox-like) feito do zero.
Kraft + recortes P&B em retícula com borda rasgada + vermelho gráfico +
fita, jornal, filme + tipografia editorial + animação stop-motion (12 fps).
Renderiza frames com PIL/numpy e codifica com ffmpeg (vídeo + SFX sintetizados).
"""
import math, os, subprocess, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageChops

W, H, FPS = 1920, 1080, 30
ANIM_FPS = 12          # animação "on twos" -> sensação stop-motion
SS = 2                 # supersampling para desenhos
RED = (212, 38, 38)
RED_DARK = (140, 20, 22)
PAPER = (242, 237, 226)
INK = (24, 22, 20)
KRAFT = (178, 136, 90)
CREAM = (236, 226, 204)

FONT_DIR = r"C:\Windows\Fonts"
SERIF_B, SERIF_BI = "georgiab.ttf", "georgiaz.ttf"
MONO, MONO_B = "consola.ttf", "consolab.ttf"
IMPACT, TIMES, TIMES_B = "impact.ttf", "times.ttf", "timesbd.ttf"


def font(name, size):
    return ImageFont.truetype(os.path.join(FONT_DIR, name), int(size))


def R(seed):
    return np.random.default_rng(seed)


# ------------------------------------------------------------------ texturas
def lowfreq(w, h, cell, r):
    gw, gh = max(2, w // max(1, cell) + 2), max(2, h // max(1, cell) + 2)
    a = (r.random((gh, gw)) * 255).astype(np.uint8)
    return np.asarray(Image.fromarray(a).resize((w, h), Image.BICUBIC), np.float32) / 255


def paper_texture(size, color, seed=0, amount=14):
    w, h = size
    r = R(seed)
    n = (lowfreq(w, h, 40, r) - .5) * amount + (r.random((h, w)) - .5) * amount * .5
    arr = np.clip(np.array(color, np.float32)[None, None, :] + n[..., None], 0, 255)
    return Image.fromarray(arr.astype(np.uint8), "RGB").convert("RGBA")


def kraft_background(seed=1):
    r = R(seed)
    base = np.array(KRAFT, np.float32)
    n = (lowfreq(W, H, 220, r) - .5) * 22 + (lowfreq(W, H, 30, r) - .5) * 10 + (r.random((H, W)) - .5) * 9
    arr = base[None, None, :] + n[..., None]
    # fibras
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(img, "RGBA")
    for _ in range(900):
        x, y = r.integers(0, W), r.integers(0, H)
        L = r.integers(4, 18); a = r.random() * math.pi
        c = int(r.integers(-30, 30))
        d.line([(x, y), (x + L * math.cos(a), y + L * math.sin(a))],
               fill=(KRAFT[0] + c, KRAFT[1] + c, KRAFT[2] + c, 70), width=1)
    return img


def torn_mask(alpha, grow, rough, seed, level=0.5):
    """alpha: L image. Retorna L com borda irregular de papel rasgado."""
    r = R(seed)
    w, h = alpha.size
    b = np.asarray(alpha.filter(ImageFilter.GaussianBlur(max(1, grow))), np.float32) / 255
    n = .75 * lowfreq(w, h, max(4, int(grow * 1.2)), r) + .25 * lowfreq(w, h, 3, r)
    thr = np.maximum(level + (n - .5) * rough, .06)
    v = (b > thr).astype(np.uint8) * 255
    m = Image.fromarray(v, "L").filter(ImageFilter.MedianFilter(5))
    return m.filter(ImageFilter.GaussianBlur(.7))


def halftone(img, cell=10, mix=.5, contrast=1.3):
    """Converte para P&B impresso: retícula de pontos 45° + tinta/papel."""
    a = img.getchannel("A")
    g = np.asarray(img.convert("RGB").convert("L"), np.float32) / 255
    g = np.clip((g - .5) * contrast + .5, 0, 1)
    h, w = g.shape
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    c = s = math.sqrt(.5)
    u = (xx * c + yy * s) / cell; v = (-xx * s + yy * c) / cell
    fu = u - np.floor(u) - .5; fv = v - np.floor(v) - .5
    d = np.sqrt(fu * fu + fv * fv) / .7071
    ink = np.clip((np.sqrt(1 - g) * .98 - d) * cell * .5 + .5, 0, 1)
    out = g * (1 - mix) + (1 - ink) * mix
    lo = np.array(INK, np.float32); hi = np.array(PAPER, np.float32)
    rgb = lo + (hi - lo) * out[..., None]
    res = Image.fromarray(rgb.astype(np.uint8), "RGB").convert("RGBA")
    res.putalpha(a)
    return res


def drop_shadow(img, blur=9, off=(7, 11), opacity=.5):
    pad = blur * 3 + max(abs(off[0]), abs(off[1]))
    w, h = img.size
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    a = img.getchannel("A").point(lambda v: int(v * opacity))
    sh = Image.new("RGBA", img.size, (12, 9, 6, 255)); sh.putalpha(a)
    tmp = Image.new("RGBA", out.size, (0, 0, 0, 0))
    tmp.paste(sh, (pad + off[0], pad + off[1]))
    tmp = tmp.filter(ImageFilter.GaussianBlur(blur))
    out.alpha_composite(tmp)
    out.alpha_composite(img, (pad, pad))
    return out.crop(out.getbbox())


def cutout(img, border=10, rough=.35, seed=0, shadow=True, paper=PAPER):
    """Recorte de revista: borda de papel branco rasgado + sombra."""
    pad = border * 3 + 8
    w, h = img.size
    big = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    big.paste(img, (pad, pad), img)
    out = Image.new("RGBA", big.size, (0, 0, 0, 0))
    if border > 0:
        pm = torn_mask(big.getchannel("A"), border, rough, seed, level=.13)
        pt = paper_texture(big.size, paper, seed)
        pt.putalpha(pm)
        out.alpha_composite(pt)
    out.alpha_composite(big)
    out = out.crop(out.getbbox())
    return drop_shadow(out) if shadow else out


# --------------------------------------------------------------- helpers 2D
def grid(w, h):
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    return xx / w, yy / h


def shaded(mask, lum, color=(255, 255, 255)):
    lum = np.clip(lum, 0, 1)
    rgb = np.array(color, np.float32)[None, None, :] * lum[..., None]
    img = Image.fromarray(rgb.astype(np.uint8), "RGB").convert("RGBA")
    img.putalpha(mask)
    return img


def sphere_lum(w, h, cx=.36, cy=.32, base=.35, k=.75):
    xn, yn = grid(w, h)
    d = np.sqrt((xn - cx) ** 2 + (yn - cy) ** 2)
    return base + k * np.clip(1 - d * 1.5, 0, 1) ** 1.4


def edge_dark(mask, rad, amt=.35):
    m = np.asarray(mask.filter(ImageFilter.GaussianBlur(rad)), np.float32) / 255
    return 1 - amt + amt * m


def finish(base, spot=None, w=None, h=None, border=9, seed=0, cell=10, ht=True, shadow=True):
    img = halftone(base, cell=cell) if ht else base
    if spot is not None:
        img.alpha_composite(spot)
    if w:
        img = img.resize((w, h), Image.LANCZOS)
    return cutout(img, border=border, seed=seed, shadow=shadow) if border else (drop_shadow(img) if shadow else img)


def text_size(fnt, text):
    b = fnt.getbbox(text)
    return b[2] - b[0], b[3] - b[1], b


# ------------------------------------------------------------------- objetos
def chip_shape(w, h, seed):
    r = R(seed)
    pts = []
    k = r.random(6) * 2 * math.pi
    for i in range(48):
        a = i / 48 * 2 * math.pi
        rr = 1 + .07 * math.sin(3 * a + k[0]) + .05 * math.sin(5 * a + k[1]) + .03 * r.standard_normal()
        pts.append((w / 2 + math.cos(a) * w * .46 * rr, h / 2 + math.sin(a) * h * .46 * rr))
    return pts


def chip(w=170, h=140, seed=0):
    S = SS; w2, h2 = w * S, h * S
    m = Image.new("L", (w2, h2)); ImageDraw.Draw(m).polygon(chip_shape(w2, h2, seed), fill=255)
    xn, yn = grid(w2, h2); r = R(seed)
    ang = r.random() * math.pi
    rid = np.sin((xn * math.cos(ang) + yn * math.sin(ang)) * 38)
    lum = .78 + .13 * rid - .2 * (lowfreq(w2, h2, 14, r) - .5)
    lum *= edge_dark(m, 10, .45)
    lum -= .45 * (r.random((h2, w2)) > .993)  # tempero
    base = shaded(m, lum)
    return finish(base, None, w, h, border=6, seed=seed)


def chips_bag(w=470, h=650, seed=3, small=False):
    S = SS; w2, h2 = w * S, h * S
    y0, y1 = .05 * h2, .95 * h2
    def side(y, left):
        b = math.sin(math.pi * (y - y0) / (y1 - y0))
        x = .11 * w2 - .085 * w2 * b
        return x if left else w2 - x
    pts = []
    n = 16
    for i in range(n + 1):  # topo serrilhado
        pts.append((side(y0, True) + (side(y0, False) - side(y0, True)) * i / n, y0 - (.012 * h2 if i % 2 else 0)))
    for i in range(1, 40):
        y = y0 + (y1 - y0) * i / 40; pts.append((side(y, False), y))
    for i in range(n, -1, -1):
        pts.append((side(y1, True) + (side(y1, False) - side(y1, True)) * i / n, y1 + (.012 * h2 if i % 2 else 0)))
    for i in range(39, 0, -1):
        y = y0 + (y1 - y0) * i / 40; pts.append((side(y, True), y))
    m = Image.new("L", (w2, h2)); ImageDraw.Draw(m).polygon(pts, fill=255)
    xn, yn = grid(w2, h2); r = R(seed)
    lum = .42 + .45 * np.sin(np.pi * np.clip(xn, 0, 1)) ** .7
    for k in (.42, .78):
        lum += .32 * np.exp(-(((xn * .8 + yn * .45) - k) / .035) ** 2)
    lum += (lowfreq(w2, h2, 90, r) - .5) * .22
    crimp = (yn < .13) | (yn > .87)
    lum = np.where(crimp, lum * (.75 + .25 * np.sin(xn * w2 / 7)), lum)
    lum *= edge_dark(m, 14, .4)
    base = shaded(m, lum)
    d = ImageDraw.Draw(base)
    # faixa e chips ilustrados
    f = font(MONO_B, w2 * .05)
    t = "BATATA ONDULADA"; tw, _, _ = text_size(f, t)
    d.text(((w2 - tw) / 2, .17 * h2), t, font=f, fill=(40, 40, 40, 255))
    for i, (cx, cy) in enumerate([(.33, .74), (.55, .78), (.7, .7)]):
        cw = int(.3 * w2); ch = int(.22 * w2)
        cp = Image.new("L", (cw, ch)); ImageDraw.Draw(cp).polygon(chip_shape(cw, ch, seed + i + 9), fill=255)
        xs, ys = grid(cw, ch)
        cl = .85 + .1 * np.sin((xs + ys) * 30); cl *= edge_dark(cp, 8, .5)
        base.alpha_composite(shaded(cp, cl), (int(cx * w2 - cw / 2), int(cy * h2 - ch / 2)))
    # spot: selo vermelho com marca inventada
    spot = Image.new("RGBA", (w2, h2), (0, 0, 0, 0)); sd = ImageDraw.Draw(spot)
    cx, cy, rr = .5 * w2, .43 * h2, .3 * w2
    sd.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=RED + (255,))
    sd.ellipse([cx - rr * .9, cy - rr * .9, cx + rr * .9, cy + rr * .9], outline=PAPER + (255,), width=int(w2 * .012))
    f = font(IMPACT, rr * .62); t = "KROK!"
    tw, th, b = text_size(f, t)
    sd.text((cx - tw / 2 - b[0], cy - th / 2 - b[1] - rr * .08), t, font=f, fill=PAPER + (255,))
    f2 = font(MONO_B, rr * .17); t2 = "SABOR ORIGINAL"
    tw2, _, b2 = text_size(f2, t2)
    sd.text((cx - tw2 / 2 - b2[0], cy + rr * .38), t2, font=f2, fill=PAPER + (255,))
    # sombreado do spot (multiplicado pela luz do saco)
    sa = np.asarray(spot, np.float32)
    sh = np.clip(lum, .35, 1.15)[..., None]
    sa[..., :3] = np.clip(sa[..., :3] * (.55 + .45 * sh), 0, 255)
    sa[..., 3] *= np.asarray(m, np.float32) / 255
    spot = Image.fromarray(sa.astype(np.uint8), "RGBA")
    return finish(base, spot, w, h, border=10, seed=seed)


def crown(w=300, h=200, seed=4):
    S = SS; w2, h2 = w * S, h * S
    m = Image.new("L", (w2, h2)); d = ImageDraw.Draw(m)
    pts = [(.06, .95), (.06, .45), (.22, .68), (.33, .22), (.5, .6), (.67, .22), (.78, .68), (.94, .45), (.94, .95)]
    d.polygon([(x * w2, y * h2) for x, y in pts], fill=255)
    for x, y in [(.06, .4), (.33, .17), (.67, .17), (.94, .4), (.5, .12)]:
        rr = .055 * w2; d.ellipse([x * w2 - rr, y * h2 - rr, x * w2 + rr, y * h2 + rr], fill=255)
    d.polygon([(.42 * w2, .62 * h2), (.5 * w2, .14 * h2), (.58 * w2, .62 * h2)], fill=255)
    xn, yn = grid(w2, h2)
    lum = .55 + .35 * np.sin(xn * np.pi * 4) * .5 + .3 * (1 - yn)
    lum = np.where((yn > .74) & (yn < .9), lum * .7 + .15, lum)
    lum *= edge_dark(m, 6, .4)
    base = shaded(m, lum)
    spot = Image.new("RGBA", (w2, h2), (0, 0, 0, 0)); sd = ImageDraw.Draw(spot)
    for x in (.22, .5, .78):
        rr = .045 * w2; sd.ellipse([x * w2 - rr, .82 * h2 - rr, x * w2 + rr, .82 * h2 + rr], fill=RED + (255,))
    return finish(base, spot, w, h, border=8, seed=seed)


def balloon(w=200, h=330, seed=5, red=False):
    S = SS; w2, h2 = w * S, h * S
    m = Image.new("L", (w2, h2)); d = ImageDraw.Draw(m)
    bh = .62 * h2
    d.ellipse([.04 * w2, 0, .96 * w2, bh], fill=255)
    d.polygon([(.44 * w2, bh - 4), (.56 * w2, bh - 4), (.5 * w2, bh + .04 * h2)], fill=255)
    pts = [(.5 * w2 + math.sin(i / 20 * 5) * .08 * w2, bh + .04 * h2 + i / 20 * (.95 * h2 - bh)) for i in range(21)]
    d.line(pts, fill=255, width=int(2.5 * S))
    lum = sphere_lum(w2, h2, .36, .18, .35, .8)
    xn, yn = grid(w2, h2)
    lum = np.where(yn > .66, .25, lum)
    if red:
        img = shaded(m, np.clip(lum * 1.05, 0, 1.2), RED)
        a = np.asarray(img, np.float32); a[..., :3] = np.clip(a[..., :3] + (lum[..., None] > 1) * 60, 0, 255)
        img = Image.fromarray(a.astype(np.uint8), "RGBA")
        return finish(img, None, w, h, border=7, seed=seed, ht=False)
    return finish(shaded(m, lum), None, w, h, border=7, seed=seed)


def bowl_with_chips(w=520, h=360, seed=6):
    S = SS; w2, h2 = w * S, h * S
    base = Image.new("RGBA", (w2, h2), (0, 0, 0, 0))
    r = R(seed)
    for i in range(16):  # monte de chips
        cw = int(r.uniform(.18, .26) * w2); ch = int(cw * r.uniform(.6, .8))
        cp = Image.new("L", (cw, ch)); ImageDraw.Draw(cp).polygon(chip_shape(cw, ch, seed * 10 + i), fill=255)
        xs, ys = grid(cw, ch)
        cl = .82 + .1 * np.sin((xs * r.uniform(.5, 1.5) + ys) * 32); cl *= edge_dark(cp, 8, .55)
        ci = shaded(cp, cl).rotate(r.uniform(-60, 60), expand=True, resample=Image.BICUBIC)
        t = i / 15
        x = int(w2 * (.12 + .76 * r.random()) - ci.width / 2)
        y = int(h2 * (.05 + .3 * abs(t - .5) * 2 + .1 * r.random()) - ci.height / 2 + .1 * h2)
        base.alpha_composite(ci, (max(0, x), max(0, y)))
    bm = Image.new("L", (w2, h2)); d = ImageDraw.Draw(bm)
    d.chord([0, -.1 * h2, w2, 1.0 * h2], 0, 180, fill=255)
    d.rectangle([0, .42 * h2, w2, .46 * h2], fill=255)
    bm = bm.crop((0, 0, w2, h2))
    xn, yn = grid(w2, h2)
    lum = .5 + .4 * np.sin(np.pi * xn) ** .5 - .25 * yn
    lum = np.where(yn < .47, .92, lum)
    lum += .22 * np.exp(-((xn - .3) / .09) ** 2) * (yn > .47)
    bowl = shaded(bm, lum); bowl.putalpha(Image.fromarray((np.asarray(bm) * (yn > .42)).astype(np.uint8)))
    base.alpha_composite(bowl)
    return finish(base, None, w, h, border=9, seed=seed)


def bunting(w=1000, h=170, seed=7):
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    pts = [(x, 18 + 40 * math.sin(math.pi * x / w)) for x in range(0, w + 1, 10)]
    d.line(pts, fill=INK + (255,), width=3)
    cols = [RED, PAPER, INK, CREAM]
    n = 11
    for i in range(n):
        x0 = w * (i + .1) / n; x1 = w * (i + .9) / n
        y0 = 18 + 40 * math.sin(math.pi * x0 / w); y1 = 18 + 40 * math.sin(math.pi * x1 / w)
        xm = (x0 + x1) / 2; ym = (y0 + y1) / 2 + h * .62
        flag = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ImageDraw.Draw(flag).polygon([(x0, y0), (x1, y1), (xm, ym)], fill=cols[i % 4] + (255,))
        tex = paper_texture((w, h), (255, 255, 255), seed + i, 26)
        fa = np.asarray(flag, np.float32); ta = np.asarray(tex, np.float32) / 255
        fa[..., :3] *= ta[..., :3]
        img.alpha_composite(Image.fromarray(fa.astype(np.uint8), "RGBA"))
    return drop_shadow(img, 6, (4, 7), .45)


def price_tag(text="R$ 1,99", w=300, h=170, seed=8):
    S = SS; w2, h2 = w * S, h * S
    img = Image.new("RGBA", (w2, h2), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.polygon([(.2 * w2, .05 * h2), (w2, .05 * h2), (w2, .95 * h2), (.2 * w2, .95 * h2), (0, .5 * h2)], fill=CREAM + (255,))
    d.ellipse([.1 * w2, .43 * h2, .16 * w2, .57 * h2], fill=(0, 0, 0, 0))
    f = font(IMPACT, h2 * .5); tw, th, b = text_size(f, text)
    d.text((.6 * w2 - tw / 2 - b[0], .5 * h2 - th / 2 - b[1]), text, font=f, fill=RED + (255,))
    f2 = font(MONO_B, h2 * .12); d.text((.3 * w2, .1 * h2), "OFERTA", font=f2, fill=INK + (255,))
    tex = paper_texture((w2, h2), (255, 255, 255), seed, 30)
    a = np.asarray(img, np.float32); a[..., :3] *= np.asarray(tex, np.float32)[..., :3] / 255
    img = Image.fromarray(a.astype(np.uint8), "RGBA").resize((w, h), Image.LANCZOS)
    return drop_shadow(img, 7, (5, 9), .5)


def warning_label(line2="SÓDIO", w=330, seed=9):
    S = SS
    f2s = 92 if len(line2) < 8 else 54
    lines2 = line2.split("\n")
    h = 150 + (len(lines2) - 1) * 58 + (0 if f2s > 60 else -20)
    w2, h2 = w * S, h * S
    img = Image.new("RGBA", (w2, h2), INK + (255,)); d = ImageDraw.Draw(img)
    p = 9 * S
    d.rectangle([p, p, w2 - p, h2 - p], outline=PAPER + (255,), width=4 * S)
    # lupa
    cx, cy, rr = 52 * S, 50 * S, 20 * S
    d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=PAPER + (255,), width=6 * S)
    d.line([(cx + rr * .7, cy + rr * .7), (cx + rr * 1.6, cy + rr * 1.6)], fill=PAPER + (255,), width=9 * S)
    f1 = font(MONO_B, 34 * S); d.text((92 * S, 26 * S), "ALTO EM", font=f1, fill=PAPER + (255,))
    f2 = font(IMPACT, f2s * S * (.62 if f2s < 60 else .7))
    y = 78 * S
    for ln in lines2:
        d.text((26 * S, y), ln, font=f2, fill=PAPER + (255,)); y += 58 * S
    img = img.resize((w, h), Image.LANCZOS)
    return cutout(img, border=7, seed=seed)


def ingredients_scrap(w=480, h=560, seed=10):
    S = SS; w2, h2 = w * S, h * S
    pt = paper_texture((w2, h2), (238, 232, 214), seed, 16)
    d = ImageDraw.Draw(pt)
    fb = font(TIMES_B, 40 * S); fr = font(TIMES, 30 * S)
    d.text((30 * S, 26 * S), "INGREDIENTES:", font=fb, fill=INK + (255,))
    txt = ("farinha de milho, gordura vegetal hidrogenada, maltodextrina, sal, "
           "realçador de sabor glutamato monossódico, aromatizantes, corante "
           "caramelo IV, antioxidante TBHQ, açúcar, amido modificado, "
           "proteína de soja, emulsificante lecitina.")
    words = txt.split(); line = ""; y = 86 * S; lines = []
    for wd in words:
        t = (line + " " + wd).strip()
        if fr.getlength(t) > w2 - 60 * S:
            lines.append(line); line = wd
        else:
            line = t
    lines.append(line)
    marks = []
    for ln in lines:
        d.text((30 * S, y), ln, font=fr, fill=(40, 36, 32, 255))
        if any(k in ln for k in ("hidrogenada", "glutamato", "TBHQ")):
            marks.append((y, fr.getlength(ln)))
        y += 40 * S
    d.text((30 * S, y + 20 * S), "INFORMAÇÃO NUTRICIONAL", font=font(TIMES_B, 26 * S), fill=INK + (255,))
    for i in range(5):
        yy = y + 64 * S + i * 34 * S
        d.line([(30 * S, yy), (w2 - 30 * S, yy)], fill=(60, 55, 50, 255), width=2 * S)
        d.text((34 * S, yy + 4 * S), ["Valor energético", "Gorduras totais", "Gorduras saturadas", "Sódio", "Carboidratos"][i],
               font=font(TIMES, 24 * S), fill=(50, 45, 40, 255))
        d.text((w2 - 140 * S, yy + 4 * S), ["520 kcal", "32 g", "14 g", "980 mg", "54 g"][i],
               font=font(TIMES_B, 24 * S), fill=(50, 45, 40, 255))
    # marca-texto vermelho
    hl = Image.new("RGBA", (w2, h2), (0, 0, 0, 0)); hd = ImageDraw.Draw(hl)
    r = R(seed)
    for (yy, L) in marks:
        pts = [(26 * S + i / 12 * L, yy + 40 * S + r.normal() * 2 * S) for i in range(13)]
        hd.line(pts, fill=RED + (230,), width=5 * S)
    pt.alpha_composite(hl)
    m = Image.new("L", (w2, h2), 0); ImageDraw.Draw(m).rectangle([10 * S, 10 * S, w2 - 10 * S, h2 - 10 * S], fill=255)
    pt.putalpha(torn_mask(m, 8 * S, .5, seed))
    pt = pt.resize((w, h), Image.LANCZOS)
    return drop_shadow(pt)


def newspaper(w=520, h=380, seed=11, headline="O REI DAS PRATELEIRAS"):
    S = 1
    r = R(seed)
    pt = paper_texture((w, h), (226, 219, 200), seed, 18)
    d = ImageDraw.Draw(pt)
    fb = font(TIMES_B, 38)
    d.text((22, 18), headline, font=fb, fill=(45, 42, 38, 255))
    d.line([(22, 66), (w - 22, 66)], fill=(60, 56, 50, 255), width=2)
    cols = 3; cw = (w - 44 - (cols - 1) * 14) / cols
    for c in range(cols):
        x = 22 + c * (cw + 14); y = 80
        while y < h - 20:
            L = cw * (r.uniform(.7, 1) if r.random() > .12 else r.uniform(.2, .5))
            d.line([(x, y), (x + L, y)], fill=(95, 90, 82, 255), width=3); y += 10
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rectangle([8, 8, w - 8, h - 8], fill=255)
    pt.putalpha(torn_mask(m, 7, .6, seed))
    return drop_shadow(pt, 6, (4, 7), .35)


def film_strip(length=1100, h=170, seed=12, frames=None):
    r = R(seed)
    img = Image.new("RGBA", (length, h), (22, 20, 19, 255)); d = ImageDraw.Draw(img)
    for x in range(10, length, 34):
        d.rounded_rectangle([x, 10, x + 18, 28], 3, fill=(205, 196, 176, 255))
        d.rounded_rectangle([x, h - 28, x + 18, h - 10], 3, fill=(205, 196, 176, 255))
    fw = int((h - 70) * 1.35); x = 16
    i = 0
    while x + fw < length:
        if frames:
            fr = frames[i % len(frames)].copy(); fr.thumbnail((fw, h - 70))
            bg = Image.new("RGBA", (fw, h - 70), (205, 198, 182, 255))
            bg.alpha_composite(fr, ((fw - fr.width) // 2, (h - 70 - fr.height) // 2))
            fr = halftone(bg, cell=5)
        else:
            g = lowfreq(fw, h - 70, 20, r)
            fr = halftone(Image.fromarray((g * 255).astype(np.uint8)).convert("RGBA"), cell=5)
        img.paste(fr, (x, 35)); x += fw + 14; i += 1
    return drop_shadow(img, 6, (4, 8), .45)


def tape(w=180, h=54, seed=13):
    img = paper_texture((w, h), (232, 222, 192), seed, 20)
    m = Image.new("L", (w, h), 0); ImageDraw.Draw(m).rectangle([6, 0, w - 6, h], fill=200)
    tm = torn_mask(m, 4, .8, seed)
    a = np.minimum(np.asarray(tm, np.float32), 175)
    img.putalpha(Image.fromarray(a.astype(np.uint8)))
    return img


def red_circle(r=280, seed=14, color=RED):
    s = 2 * r + 40
    m = Image.new("L", (s, s)); ImageDraw.Draw(m).ellipse([20, 20, s - 20, s - 20], fill=255)
    img = paper_texture((s, s), color, seed, 22)
    img.putalpha(torn_mask(m, 6, .5, seed))
    return drop_shadow(img, 8, (5, 9), .4)


def sunburst(r=620, n=18, seed=15, color=RED):
    s = 2 * r
    m = Image.new("L", (s, s)); d = ImageDraw.Draw(m)
    for i in range(n):
        a0 = i / n * 2 * math.pi; a1 = a0 + math.pi / n * .9
        d.polygon([(r, r), (r + math.cos(a0) * r * 1.5, r + math.sin(a0) * r * 1.5),
                   (r + math.cos(a1) * r * 1.5, r + math.sin(a1) * r * 1.5)], fill=255)
    c = Image.new("L", (s, s)); ImageDraw.Draw(c).ellipse([0, 0, s, s], fill=255)
    m = ImageChops.multiply(m, torn_mask(c, 10, .5, seed))
    img = paper_texture((s, s), color, seed, 22); img.putalpha(m)
    return img


def torn_strip(w=1300, h=210, seed=16, color=RED):
    m = Image.new("L", (w, h)); ImageDraw.Draw(m).rectangle([0, 16, w, h - 16], fill=255)
    img = paper_texture((w, h), color, seed, 24); img.putalpha(torn_mask(m, 9, .7, seed))
    return drop_shadow(img, 7, (4, 8), .35)


def brush_line(d, pts, width, color, r):
    for i in range(len(pts) - 1):
        (x0, y0), (x1, y1) = pts[i], pts[i + 1]
        wv = width * (.8 + .4 * r.random())
        d.line([(x0, y0), (x1, y1)], fill=color, width=int(wv))
        d.ellipse([x1 - wv / 2, y1 - wv / 2, x1 + wv / 2, y1 + wv / 2], fill=color)


def red_arrow(length=260, seed=17, bend=.25):
    r = R(seed); S = SS
    w2, h2 = int(length * S), int(length * .7 * S)
    img = Image.new("RGBA", (w2, h2), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    pts = []
    for i in range(25):
        t = i / 24
        pts.append((w2 * (.06 + .82 * t), h2 * (.62 - math.sin(math.pi * t) * bend) + r.normal() * 1.5 * S))
    brush_line(d, pts, 11 * S, RED + (255,), r)
    ex, ey = pts[-1]; px, py = pts[-4]
    a = math.atan2(ey - py, ex - px)
    for s in (-1, 1):
        aa = a + math.pi - s * .5
        brush_line(d, [(ex, ey), (ex + math.cos(aa) * 60 * S, ey + math.sin(aa) * 60 * S)], 11 * S, RED + (255,), r)
    return img.resize((w2 // S, h2 // S), Image.LANCZOS)


def red_x(size=420, seed=18):
    r = R(seed); S = SS; s = size * S
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    for (a, b) in [((.1, .12), (.9, .88)), ((.88, .1), (.12, .9))]:
        pts = [(s * (a[0] + (b[0] - a[0]) * t / 20) + r.normal() * 3 * S, s * (a[1] + (b[1] - a[1]) * t / 20) + r.normal() * 3 * S) for t in range(21)]
        brush_line(d, pts, 34 * S, RED + (235,), r)
    g = torn_mask(img.getchannel("A"), 2, .9, seed)
    img.putalpha(ImageChops.multiply(img.getchannel("A"), g))
    return drop_shadow(img.resize((size, size), Image.LANCZOS), 6, (4, 7), .4)


def stamp(text="ACABOU", w=760, h=250, seed=19, color=RED):
    S = SS; w2, h2 = w * S, h * S
    img = Image.new("RGBA", (w2, h2), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    d.rounded_rectangle([8 * S, 8 * S, w2 - 8 * S, h2 - 8 * S], 18 * S, outline=color + (255,), width=12 * S)
    d.rounded_rectangle([28 * S, 28 * S, w2 - 28 * S, h2 - 28 * S], 10 * S, outline=color + (255,), width=4 * S)
    f = font(IMPACT, h2 * .62); tw, th, b = text_size(f, text)
    d.text(((w2 - tw) / 2 - b[0], (h2 - th) / 2 - b[1]), text, font=f, fill=color + (255,))
    r = R(seed)
    n = lowfreq(w2, h2, 6, r) * .6 + r.random((h2, w2)) * .4
    a = np.asarray(img.getchannel("A"), np.float32) * (n > .3) * np.clip(.75 + n * .4, 0, 1)
    img.putalpha(Image.fromarray(a.astype(np.uint8)))
    return img.resize((w, h), Image.LANCZOS)


def apple(w=230, h=240, seed=20):
    S = SS; w2, h2 = w * S, h * S
    m = Image.new("L", (w2, h2)); d = ImageDraw.Draw(m)
    d.ellipse([.02 * w2, .18 * h2, .6 * w2, h2 * .98], fill=255)
    d.ellipse([.4 * w2, .18 * h2, .98 * w2, h2 * .98], fill=255)
    d.ellipse([.15 * w2, .3 * h2, .85 * w2, h2], fill=255)
    d.line([(.5 * w2, .26 * h2), (.54 * w2, .02 * h2)], fill=255, width=int(8 * S))
    d.ellipse([.55 * w2, .02 * h2, .85 * w2, .16 * h2], fill=255)
    lum = sphere_lum(w2, h2, .33, .4, .3, .75)
    xn, yn = grid(w2, h2)
    lum = np.where(yn < .2, .35, lum)
    lum *= edge_dark(m, 12, .3)
    return finish(shaded(m, lum), None, w, h, border=8, seed=seed)


def almond(w=120, h=80, seed=21):
    S = SS; w2, h2 = w * S, h * S
    m = Image.new("L", (w2, h2)); d = ImageDraw.Draw(m)
    pts = [(w2 * (.5 + .48 * math.cos(a)) * (1 + .12 * math.cos(a)), h2 * (.5 + .42 * math.sin(a)))
           for a in np.linspace(0, 2 * math.pi, 60)]
    d.polygon(pts, fill=255)
    xn, yn = grid(w2, h2); r = R(seed)
    lum = .45 + .25 * np.sin(yn * 60 + lowfreq(w2, h2, 10, r) * 6) + .2 * (1 - yn)
    lum *= edge_dark(m, 8, .45)
    return finish(shaded(m, lum), None, w, h, border=5, seed=seed)


def chickpea(s=70, seed=22):
    S = SS; s2 = s * S
    m = Image.new("L", (s2, s2)); d = ImageDraw.Draw(m)
    d.ellipse([.05 * s2, .1 * s2, .95 * s2, .95 * s2], fill=255)
    d.ellipse([.35 * s2, .02 * s2, .65 * s2, .3 * s2], fill=255)
    lum = sphere_lum(s2, s2, .35, .35, .45, .6)
    return finish(shaded(m, lum * edge_dark(m, 6, .3)), None, s, s, border=4, seed=seed)


def carrot(w=120, h=380, seed=23):
    S = SS; w2, h2 = w * S, h * S
    m = Image.new("L", (w2, h2)); d = ImageDraw.Draw(m)
    d.polygon([(.1 * w2, .3 * h2), (.9 * w2, .3 * h2), (.52 * w2, h2)], fill=255)
    d.ellipse([.1 * w2, .26 * h2, .9 * w2, .36 * h2], fill=255)
    for i, dx in enumerate((-.25, 0, .25)):
        d.polygon([(.5 * w2, .3 * h2), ((.5 + dx - .08) * w2, .02 * h2), ((.5 + dx + .08) * w2, .02 * h2)], fill=255)
    xn, yn = grid(w2, h2)
    lum = .55 + .3 * np.sin(np.pi * xn) - .12 * (np.sin(yn * 90) > .7)
    lum = np.where(yn < .28, .3 + .2 * np.sin(xn * 40), lum)
    return finish(shaded(m, lum * edge_dark(m, 8, .3)), None, w, h, border=7, seed=seed)


def protein_bar(w=380, h=130, seed=24):
    S = SS; w2, h2 = w * S, h * S
    m = Image.new("L", (w2, h2)); d = ImageDraw.Draw(m)
    d.rectangle([.06 * w2, .1 * h2, .94 * w2, .9 * h2], fill=255)
    for i in range(12):
        y = .1 * h2 + i / 11 * .8 * h2
        d.polygon([(.06 * w2, y - .04 * h2), (0, y), (.06 * w2, y + .04 * h2)], fill=255)
        d.polygon([(.94 * w2, y - .04 * h2), (w2, y), (.94 * w2, y + .04 * h2)], fill=255)
    xn, yn = grid(w2, h2)
    lum = .85 - .3 * np.abs(yn - .35) + .1 * np.sin(xn * 12)
    base = shaded(m, lum)
    spot = Image.new("RGBA", (w2, h2), (0, 0, 0, 0)); sd = ImageDraw.Draw(spot)
    f = font(IMPACT, h2 * .42); sd.text((.12 * w2, .2 * h2), "PROTEÍNA", font=f, fill=INK + (255,))
    sd.rounded_rectangle([.7 * w2, .22 * h2, .9 * w2, .78 * h2], 8 * S, fill=RED + (255,))
    f2 = font(IMPACT, h2 * .34); sd.text((.725 * w2, .28 * h2), "20g", font=f2, fill=PAPER + (255,))
    return finish(base, spot, w, h, border=8, seed=seed)


def shelf(w=1100, h=70, seed=25):
    S = 1
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    xn, yn = grid(w, h); r = R(seed)
    lum = .55 + .15 * np.sin(yn * 30 + lowfreq(w, h, 40, r) * 10) - .25 * (yn > .7)
    m = Image.new("L", (w, h), 255)
    return finish(shaded(m, lum), None, None, None, border=7, seed=seed, cell=6)


def polaroid(content, w=300, seed=26, caption=None):
    c = content.copy(); c.thumbnail((w - 40, w - 40))
    h = w + 60
    card = paper_texture((w, h), (245, 242, 234), seed, 10)
    inner = Image.new("RGBA", (w - 40, w - 40), (200, 192, 176, 255))
    inner.alpha_composite(c, ((inner.width - c.width) // 2, (inner.height - c.height) // 2))
    card.paste(halftone(inner, cell=6), (20, 20))
    if caption:
        f = font(MONO_B, 22); d = ImageDraw.Draw(card)
        tw = f.getlength(caption); d.text(((w - tw) / 2, h - 46), caption, font=f, fill=INK + (255,))
    return drop_shadow(card)


# --------------------------------------------------------------- tipografia
def text_img(text, fname, size, fill, shadow=True, tracking=0, max_w=None, stroke=0, stroke_fill=None):
    if max_w:
        while size > 20:
            f = font(fname, size)
            tw = f.getlength(text) + tracking * len(text)
            if tw <= max_w: break
            size -= 2
    f = font(fname, size)
    asc, desc = f.getmetrics()
    tw = int(f.getlength(text) + tracking * len(text)) + 40 + stroke * 2
    th = asc + desc + 30 + stroke * 2
    img = Image.new("RGBA", (tw, th), (0, 0, 0, 0)); d = ImageDraw.Draw(img)
    x = 20 + stroke
    if tracking:
        for ch in text:
            d.text((x, 12 + stroke), ch, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
            x += f.getlength(ch) + tracking
    else:
        d.text((x, 12 + stroke), text, font=f, fill=fill, stroke_width=stroke, stroke_fill=stroke_fill)
    img = img.crop(img.getbbox())
    if shadow:
        img = drop_shadow(img, 5, (3, 5), .55)
    return img


# --------------------------------------------------------------- animação
def ease_out_back(p, s=1.9):
    p -= 1
    return 1 + (s + 1) * p ** 3 + s * p ** 2


def ease_out_cubic(p):
    return 1 - (1 - p) ** 3


def ease_in_out(p):
    return 3 * p * p - 2 * p * p * p


class Layer:
    """Elemento da colagem. x,y = centro. Tempos relativos ao início da cena."""
    _id = 0

    def __init__(self, img, x, y, t_in=0., rot=0., scale=1., enter="drop", dur=.33,
                 wobble=0., path=None, sfx="paper", shake=0, anchor="center", stop=False):
        self.img, self.x, self.y, self.t_in = img, x, y, t_in
        self.rot, self.scale, self.enter, self.dur = rot, scale, enter, dur
        self.wobble, self.path, self.sfx, self.shake = wobble, path, sfx, shake
        self.anchor = anchor
        self.stop = stop  # True => anima suave (texto), False => quantizado (stop-motion)
        Layer._id += 1; self.id = Layer._id
        self._key = None; self._cache = None
        if enter == "slap" and dur == .33: self.dur = .16

    def state(self, t):
        tl = t - self.t_in
        if tl < 0: return None
        p = min(1., tl / self.dur)
        dx = dy = 0.; s = self.scale; rot = self.rot
        e = self.enter
        if e == "drop":
            k = ease_out_back(p); dy = -(1 - k) * 240; s *= 1 + (1 - k) * .12
        elif e == "pop":
            s *= max(.02, ease_out_back(p))
        elif e == "slap":
            k = ease_out_cubic(p); s *= 1 + (1 - k) * 1.1; rot += (1 - k) * 12
        elif e == "slide_l":
            dx = -(1 - ease_out_back(p, 1.2)) * 1400
        elif e == "slide_r":
            dx = (1 - ease_out_back(p, 1.2)) * 1400
        elif e == "rise":
            dy = (1 - ease_out_back(p, 1.3)) * 700
        elif e == "up":
            dy = (1 - ease_out_cubic(p)) * 50
        if self.path:
            o = self.path(tl)
            dx += o.get("dx", 0); dy += o.get("dy", 0); rot += o.get("rot", 0); s *= o.get("scale", 1)
        if self.wobble:
            step = int(t * ANIM_FPS)
            h = math.sin(self.id * 91.7 + step * 12.9898) * 43758.5453
            h = h - math.floor(h)
            h2 = math.sin(self.id * 17.3 + step * 78.233) * 12345.678; h2 -= math.floor(h2)
            rot += (h - .5) * 2 * self.wobble
            dx += (h2 - .5) * 1.2; dy += (h - .5) * 1.2
        return dx, dy, rot, s

    def render(self, canvas, t):
        tq = t if self.stop else math.floor(t * ANIM_FPS) / ANIM_FPS
        st = self.state(tq)
        if st is None: return
        dx, dy, rot, s = st
        key = (round(s, 3), round(rot, 2))
        if key != self._key:
            im = self.img
            if abs(s - 1) > .002:
                im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BICUBIC)
            if abs(rot) > .01:
                im = im.rotate(rot, expand=True, resample=Image.BICUBIC)
            self._key, self._cache = key, im
        im = self._cache
        if self.anchor == "left":
            px = int(self.x + dx); py = int(self.y + dy - im.height / 2)
        else:
            px = int(self.x + dx - im.width / 2); py = int(self.y + dy - im.height / 2)
        canvas.alpha_composite(im, (px, py)) if (0 <= px and 0 <= py and px + im.width <= canvas.width and py + im.height <= canvas.height) else canvas.paste(im, (px, py), im)


class Scene:
    def __init__(self, start, end, kicker, line1, line2, caption, keywords=(), text_w=700):
        self.start, self.end = start, end
        self.layers = []
        self.caption, self.keywords = caption, set(keywords)
        x0 = 80
        k = text_img(kicker.upper(), MONO_B, 24, PAPER + (255,), tracking=7, shadow=True)
        l1 = text_img(line1, SERIF_B, 92, PAPER + (255,), max_w=text_w)
        l2 = text_img(line2, SERIF_BI, 100, RED + (255,), max_w=text_w)
        y = 70
        self.text = [Layer(k, x0, y + k.height / 2, .15, enter="up", dur=.3, wobble=0, anchor="left", sfx=None, stop=True)]
        y += k.height + 6
        self.text.append(Layer(l1, x0 - 6, y + l1.height / 2, .35, enter="up", dur=.35, wobble=0, anchor="left", sfx="tick", stop=True))
        y += l1.height - 8
        self.text.append(Layer(l2, x0 - 6, y + l2.height / 2, .75, enter="up", dur=.35, wobble=0, anchor="left", sfx="tick", stop=True))
        self._cap = None

    def add(self, *layers):
        self.layers.extend(layers)
        return layers[0] if len(layers) == 1 else layers

    def caption_words(self):
        if self._cap: return self._cap
        f = font(MONO_B, 50)
        words = self.caption.upper().split()
        imgs = []
        for wd in words:
            col = RED if wd.strip(".,!?") in {k.strip(".,!?") for k in self.keywords} else PAPER
            imgs.append(text_img(wd, MONO_B, 50, col + (255,), shadow=False, stroke=5, stroke_fill=(15, 12, 10, 255)))
        space = 26
        total = sum(i.width for i in imgs) + space * (len(imgs) - 1)
        x = (W - total) // 2; pos = []
        for im in imgs:
            pos.append((x, 1000 - im.height // 2)); x += im.width + space
        dur = self.end - self.start
        times = [.25 + i * (dur * .55) / max(1, len(imgs)) for i in range(len(imgs))]
        self._cap = list(zip(imgs, pos, times))
        return self._cap


# --------------------------------------------------------------- render
class Video:
    def __init__(self, scenes, duration, out, seed=1):
        self.scenes, self.duration, self.out = scenes, duration, out
        self.bg = kraft_background(seed).convert("RGBA")
        self.sheet = self._wipe_sheet()
        r = R(seed + 99)
        self.grain = [((r.random((H // 2, W // 2)) - .5) * 26).astype(np.float32) for _ in range(6)]
        xn, yn = grid(W, H)
        self.vign = (1 - .42 * np.clip(((xn - .5) ** 2 + (yn - .5) ** 2) * 2.2, 0, 1) ** 1.6)[..., None].astype(np.float32)
        self.cuts = [s.start for s in scenes[1:]]
        self.sfx = []

    def _wipe_sheet(self):
        w, h = 2700, 1400
        m = Image.new("L", (w, h)); ImageDraw.Draw(m).rectangle([60, 0, w - 60, h], fill=255)
        img = halftone(paper_texture((w, h), (200, 60, 55), 5, 40), cell=7, mix=.25, contrast=1.)
        a = np.asarray(img, np.float32)
        a[..., :3] = a[..., :3] * .35 + np.array(RED, np.float32) * .65
        img = Image.fromarray(a.astype(np.uint8), "RGBA")
        img.putalpha(torn_mask(m, 18, .5, 5))
        return drop_shadow(img, 14, (-10, 0), .5)

    def scene_at(self, t):
        for s in self.scenes:
            if s.start <= t < s.end: return s
        return self.scenes[-1]

    def shake_at(self, sc, tl):
        amp = 0
        for L in sc.layers:
            if L.shake:
                d = tl - L.t_in - L.dur * .8
                if 0 <= d < .25: amp = max(amp, L.shake * (1 - d / .25))
        return amp

    def frame(self, i):
        t = i / FPS
        sc = self.scene_at(t); tl = t - sc.start
        canvas = self.bg.copy()
        for L in sc.layers: L.render(canvas, tl)
        for L in sc.text: L.render(canvas, tl)
        # câmera: push-in lento + tremor de impacto
        z = 1 + .035 * (tl / (sc.end - sc.start))
        amp = self.shake_at(sc, math.floor(tl * ANIM_FPS) / ANIM_FPS)
        ox = math.sin(i * 2.3) * amp; oy = math.cos(i * 3.1) * amp
        cw, ch = W / z, H / z
        x0 = min(max((W - cw) / 2 + ox, 0), W - cw); y0 = min(max((H - ch) / 2 + oy, 0), H - ch)
        canvas = canvas.resize((W, H), Image.BICUBIC, box=(x0, y0, x0 + cw, y0 + ch))
        # legenda
        for im, (x, y), tw in sc.caption_words():
            if tl >= tw: canvas.alpha_composite(im, (x, y))
        # transição: folha vermelha rasgada
        for c in self.cuts:
            d = t - c
            if -.3 <= d <= .3:
                p = ease_in_out((d + .3) / .6)
                cx = W + self.sheet.width / 2 - p * (W + self.sheet.width)
                canvas.alpha_composite(self.sheet, (int(cx - self.sheet.width / 2), (H - self.sheet.height) // 2)) if False else \
                    canvas.paste(self.sheet, (int(cx - self.sheet.width / 2), (H - self.sheet.height) // 2), self.sheet)
        arr = np.asarray(canvas.convert("RGB"), np.float32)
        g = self.grain[(i // 2) % len(self.grain)]
        g = np.repeat(np.repeat(g, 2, 0), 2, 1)[..., None]
        flick = 1 + .012 * math.sin(int(t * ANIM_FPS) * 7.7)
        arr = (arr * flick + g) * self.vign
        # fade final
        if t > self.duration - .6:
            k = (self.duration - t) / .6
            arr = arr * k + np.array(INK, np.float32) * (1 - k)
        return np.clip(arr, 0, 255).astype(np.uint8)

    def collect_sfx(self):
        ev = []
        for sc in self.scenes:
            for L in sc.layers + sc.text:
                if L.sfx: ev.append((sc.start + L.t_in, "thud" if L.enter == "slap" else L.sfx))
        for c in self.cuts: ev.append((c - .3, "whoosh"))
        for sc in self.scenes:
            for _, _, tw in sc.caption_words(): ev.append((sc.start + tw, "type"))
        return ev

    def render(self, preview_every=None):
        os.makedirs(os.path.dirname(self.out) or ".", exist_ok=True)
        wav = self.out.replace(".mp4", "_sfx.wav")
        synth_audio(self.collect_sfx(), self.duration, wav)
        cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
               "-r", str(FPS), "-i", "-", "-i", wav, "-c:v", "libx264", "-preset", "medium", "-crf", "17",
               "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", self.out]
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        n = int(self.duration * FPS)
        for i in range(n):
            fr = self.frame(i)
            p.stdin.write(fr.tobytes())
            if preview_every and i % preview_every == 0:
                Image.fromarray(fr).save(self.out.replace(".mp4", f"_f{i:04d}.jpg"), quality=88)
            if i % 60 == 0: print(f"frame {i}/{n}", flush=True)
        p.stdin.close(); p.wait()
        print("OK", self.out)


# --------------------------------------------------------------- áudio
def synth_audio(events, duration, path, sr=48000):
    n = int(duration * sr) + sr
    out = np.zeros(n, np.float32)
    r = R(7)
    def put(t, x, gain):
        i = int(t * sr)
        if i < 0: return
        j = min(n, i + len(x)); out[i:j] += x[:j - i] * gain
    def smooth(x, k):
        return np.convolve(x, np.ones(k) / k, "same")
    for t, kind in events:
        if kind == "paper":
            L = int(.14 * sr); x = r.standard_normal(L)
            x = x - smooth(x, int(r.integers(3, 9)))
            env = np.exp(-np.linspace(0, 7, L)) * np.minimum(1, np.linspace(0, 30, L))
            put(t, x * env, .22)
            L2 = int(.09 * sr); tt = np.arange(L2) / sr
            put(t + .1, np.sin(2 * np.pi * 95 * tt) * np.exp(-tt * 40), .35)
        elif kind == "thud":
            L = int(.4 * sr); tt = np.arange(L) / sr
            x = np.sin(2 * np.pi * (60 + 50 * np.exp(-tt * 20)) * tt) * np.exp(-tt * 9)
            x += r.standard_normal(L) * np.exp(-tt * 60) * .5
            put(t + .1, x, .85)
        elif kind == "whoosh":
            L = int(.6 * sr); x = smooth(r.standard_normal(L), 12)
            env = np.sin(np.linspace(0, np.pi, L)) ** 2
            put(t, x * env, .5)
        elif kind == "tick":
            L = int(.05 * sr); tt = np.arange(L) / sr
            put(t, np.sin(2 * np.pi * 1500 * tt) * np.exp(-tt * 120), .15)
        elif kind == "type":
            L = int(.03 * sr); x = r.standard_normal(L) * np.exp(-np.linspace(0, 9, L))
            put(t, x - smooth(x, 3), .08)
        elif kind == "pop":
            L = int(.12 * sr); tt = np.arange(L) / sr
            put(t, np.sin(2 * np.pi * (700 - 2500 * tt) * tt) * np.exp(-tt * 30), .3)
    # cama: drone grave + pulso suave (sem melodia)
    tt = np.arange(n) / sr
    bed = .05 * np.sin(2 * np.pi * 55 * tt) + .03 * np.sin(2 * np.pi * 82.4 * tt)
    beat = 60 / 96
    ph = (tt % beat)
    bed += .25 * np.sin(2 * np.pi * (50 + 60 * np.exp(-ph * 30)) * ph) * np.exp(-ph * 12)
    vinyl = (r.random(n) > .9997) * r.standard_normal(n) * .3
    fade = np.clip((duration - tt) / 1.0, 0, 1) * np.clip(tt / .5, 0, 1)
    out = out + (bed + vinyl) * fade
    out = np.tanh(out * 1.2) * .85
    st = np.stack([out, out], 1)
    with wave.open(path, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes((st * 32767).astype(np.int16).tobytes())


# --------------------------------------------------------------- fotos reais
def photo(path, h=None, w=None, seed=0, crop=None, border=10, cell=9, contrast=1.35,
          color=False, shadow=True, alpha_cut=60):
    """Recorte de foto real (PNG com fundo removido por fotos.py).
    crop = (x0,y0,x1,y1) em frações. Vira P&B em retícula com borda de papel rasgado."""
    im = Image.open(path).convert("RGBA")
    if crop:
        im = im.crop((int(crop[0] * im.width), int(crop[1] * im.height),
                      int(crop[2] * im.width), int(crop[3] * im.height)))
    # limpa franjas/semitransparências do remove-bg e fica com a maior peça
    a = np.asarray(im.getchannel("A"), np.float32)
    a = np.where(a < alpha_cut, 0, np.clip((a - alpha_cut) / (200 - alpha_cut), 0, 1) * 255)
    m = Image.fromarray(a.astype(np.uint8)).filter(ImageFilter.MedianFilter(5))
    im.putalpha(m)
    im = im.crop(im.getbbox())
    if h: w = int(im.width * h / im.height)
    elif w: h = int(im.height * w / im.width)
    else: w, h = im.size
    big = im.resize((w * SS, h * SS), Image.LANCZOS)
    if color:
        img = big
    else:
        rgb = big.convert("RGB")
        from PIL import ImageOps
        rgb = ImageOps.autocontrast(rgb.convert("L"), cutoff=1).convert("RGB")
        tmp = rgb.convert("RGBA"); tmp.putalpha(big.getchannel("A"))
        img = halftone(tmp, cell=cell * SS / 2 * 1.0 + 3, mix=.45, contrast=contrast)
    img = img.resize((w, h), Image.LANCZOS)
    if border:
        return cutout(img, border=border, seed=seed, shadow=shadow)
    return drop_shadow(img) if shadow else img
