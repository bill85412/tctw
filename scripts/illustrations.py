"""
真航線 原創航空插畫（全部用程式從零繪製，不參考任何照片）
提供 render_scene(scene, w, h, seed, accent) -> RGBA Image
scene: narrowbody / widebody / fighter / helicopter / bizjet / tower
"""
import math, random
from PIL import Image, ImageDraw, ImageFilter

PALETTES = {
    # 名稱: (天頂, 地平線, 太陽/光暈, 雲, 遠山)
    "dawn":  ((22, 34, 66), (236, 150, 98), (255, 214, 150), (250, 196, 170), (44, 46, 74)),
    "day":   ((36, 92, 158), (150, 196, 228), (255, 246, 220), (240, 246, 252), (70, 104, 140)),
    "dusk":  ((30, 24, 68), (214, 98, 110), (255, 180, 130), (232, 150, 160), (40, 30, 60)),
    "night": ((6, 12, 28), (24, 46, 82), (210, 226, 255), (60, 78, 110), (12, 20, 36)),
}


def lerp(a, b, t):
    return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(len(a)))


def bez(p0, p1, p2, n=16):
    return [((1 - t) ** 2 * p0[0] + 2 * (1 - t) * t * p1[0] + t * t * p2[0],
             (1 - t) ** 2 * p0[1] + 2 * (1 - t) * t * p1[1] + t * t * p2[1]) for t in [i / n for i in range(n + 1)]]


class Pen:
    """把 0~1 的機身座標轉成畫布座標（含縮放、旋轉、位移）"""
    def __init__(self, cx, cy, L, ang_deg, flip=False):
        self.cx, self.cy, self.L = cx, cy, L
        self.a = math.radians(ang_deg)
        self.flip = flip

    def __call__(self, pts):
        out = []
        for x, y in pts:
            x, y = (x - 0.5) * self.L, y * self.L
            if self.flip:
                x = -x
            out.append((self.cx + x * math.cos(self.a) - y * math.sin(self.a),
                        self.cy + x * math.sin(self.a) + y * math.cos(self.a)))
        return out

    def pt(self, x, y):
        return self(([x, y],))[0]


# ── 背景 ──────────────────────────────────────────
def sky(w, h, pal, rnd, horizon=0.78):
    top, hor, sun, cloud, hill = PALETTES[pal]
    img = Image.new("RGBA", (w, h))
    d = ImageDraw.Draw(img)
    for y in range(h):
        t = min(1, y / (h * horizon))
        d.line([(0, y), (w, y)], fill=lerp(top, hor, t ** 1.6) + (255,))
    # 太陽或月亮光暈
    sx, sy = int(w * rnd.uniform(0.55, 0.9)), int(h * (horizon - rnd.uniform(0.05, 0.3)))
    glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    for r, a in [(int(h * 0.55), 40), (int(h * 0.32), 60), (int(h * 0.16), 90)]:
        gd.ellipse([sx - r, sy - r, sx + r, sy + r], fill=sun + (a,))
    glow = glow.filter(ImageFilter.GaussianBlur(h * 0.06))
    img = Image.alpha_composite(img, glow)
    d = ImageDraw.Draw(img)
    disc = int(h * (0.05 if pal != "night" else 0.035))
    d.ellipse([sx - disc, sy - disc, sx + disc, sy + disc], fill=sun + (255,))
    if pal == "night":
        for _ in range(160):
            x, y = rnd.randrange(w), rnd.randrange(int(h * horizon * 0.8))
            r = rnd.choice([1, 1, 1, 2, 2, 3])
            d.ellipse([x - r, y - r, x + r, y + r], fill=(230, 236, 255, rnd.randint(80, 220)))
    return img, (sx, sy)


def clouds(img, pal, rnd, band=(0.35, 0.8), count=5, alpha=150):
    w, h = img.size
    col = lerp(PALETTES[pal][3], (255, 255, 255), 0.15)
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    for _ in range(count):
        cx, cy = rnd.uniform(-0.1, 1.1) * w, rnd.uniform(*band) * h
        cw = rnd.uniform(0.18, 0.4) * w
        for _ in range(9):
            ex = cx + rnd.uniform(-0.5, 0.5) * cw
            ey = cy + rnd.uniform(-0.06, 0.04) * h
            rx, ry = rnd.uniform(0.08, 0.16) * w, rnd.uniform(0.03, 0.07) * h
            d.ellipse([ex - rx, ey - ry, ex + rx, ey + ry], fill=col + (alpha,))
        d.rectangle([cx - cw * 0.55, cy, cx + cw * 0.55, cy + h * 0.03], fill=col + (alpha,))
    # 平底雲：把下緣切平
    d.rectangle([0, int(band[1] * h + h * 0.04), w, h], fill=(0, 0, 0, 0))
    layer = layer.filter(ImageFilter.GaussianBlur(w * 0.0025))
    return Image.alpha_composite(img, layer)


def ground(img, pal, rnd, horizon=0.78, runway=False):
    w, h = img.size
    hill = PALETTES[pal][4]
    d = ImageDraw.Draw(img)
    # 遠山
    pts, x = [(0, h)], 0
    y0 = h * horizon
    while x <= w:
        pts.append((x, y0 - rnd.uniform(0, 0.07) * h))
        x += rnd.uniform(0.06, 0.14) * w
    pts += [(w, y0), (w, h)]
    d.polygon(pts, fill=hill + (255,))
    d.rectangle([0, y0, w, h], fill=lerp(hill, (0, 0, 0), 0.35) + (255,))
    if runway:
        vx = w * 0.62
        d.polygon([(vx - w * 0.01, y0 + 2), (vx + w * 0.01, y0 + 2), (vx + w * 0.42, h), (vx - w * 0.30, h)],
                  fill=(46, 52, 64, 255))
        for i in range(1, 14):
            t = (i / 14) ** 1.8
            yy = y0 + (h - y0) * t
            d.line([(vx + w * 0.36 * t * 0.02, yy), (vx + w * 0.06 * t, yy + 6 * t)], fill=(230, 230, 230, 200), width=max(1, int(6 * t)))
            for side, col in [(-0.30, (255, 200, 120)), (0.42, (255, 200, 120))]:
                lx = vx + (side * w) * t
                r = max(2, int(9 * t))
                d.ellipse([lx - r, yy - r, lx + r, yy + r], fill=col + (255,))
    return img


# ── 機體 ──────────────────────────────────────────
def draw_airliner(img, pen, accent, wide=False, bizjet=False, gear=False):
    d = ImageDraw.Draw(img)
    hgt = 0.115 if wide else (0.085 if bizjet else 0.095)
    top, bot = -hgt / 2, hgt / 2
    WHITE, SHADE, LINE = (244, 246, 250), (196, 205, 220), (120, 132, 152)

    # 遠側機翼（較暗）
    d.polygon(pen([(0.50, top * 0.2), (0.60, top * 0.2), (0.40, -0.17), (0.36, -0.17)]), fill=SHADE + (255,))
    # 遠側水平尾翼
    d.polygon(pen([(0.10, top * 0.6), (0.17, top * 0.6), (0.06, -0.10), (0.03, -0.10)]), fill=SHADE + (255,))

    # 機身外形
    upper = bez((0.10, top * 0.9), (0.5, top), (0.84, top))
    nose = bez((0.84, top), (0.99, top * 0.9), (1.0, bot * 0.25)) + bez((1.0, bot * 0.25), (0.98, bot), (0.86, bot))
    lower = bez((0.86, bot), (0.4, bot), (0.25, bot)) + bez((0.25, bot), (0.08, bot * 0.6), (0.0, top * 0.55))
    tailtip = [(0.0, top * 0.55), (0.02, top * 0.95)]
    body = upper + nose + lower + tailtip
    d.polygon(pen(body), fill=WHITE + (255,))
    # 下半部陰影
    belly = [(0.86, bot * 0.15), (0.97, bot * 0.15)] + bez((0.97, bot * 0.15), (0.98, bot), (0.86, bot)) + lower[:]
    belly = [(0.86, bot * 0.15)] + [p for p in belly[1:]] + [(0.08, bot * 0.15)]
    d.polygon(pen(belly), fill=SHADE + (255,))
    # 塗裝飾條
    stripe = [(0.05, bot * 0.05), (0.93, bot * 0.05), (0.95, bot * 0.32), (0.08, bot * 0.32)]
    d.polygon(pen(stripe), fill=accent + (255,))

    # 垂直尾翼
    if bizjet:
        fin = [(0.03, top * 0.9), (0.0, top - 0.17), (0.08, top - 0.17), (0.18, top * 0.95)]
    else:
        fin = [(0.02, top * 0.9), (-0.01, top - 0.19), (0.07, top - 0.19), (0.19, top * 0.98)]
    d.polygon(pen(fin), fill=accent + (255,))
    d.polygon(pen([(0.0, top - 0.12), (-0.01, top - 0.19), (0.07, top - 0.19), (0.085, top - 0.12)]),
              fill=lerp(accent, (255, 255, 255), 0.35) + (255,))
    if bizjet:  # T 型尾
        d.polygon(pen([(-0.02, top - 0.17), (0.12, top - 0.17), (0.10, top - 0.15), (-0.01, top - 0.15)]), fill=WHITE + (255,))

    # 窗戶
    n = 34 if wide else (22 if bizjet else 28)
    xs = [0.18 + i * (0.62 / n) for i in range(n)]
    for x in xs:
        if not bizjet and abs(x - 0.42) < 0.03:
            continue
        cx, cy = pen.pt(x, top * 0.35)
        r = pen.L * (0.0075 if bizjet else 0.0055)
        d.ellipse([cx - r, cy - r * 1.25, cx + r, cy + r * 1.25], fill=(54, 70, 96, 255))
    # 駕駛艙窗
    d.polygon(pen([(0.905, top * 0.55), (0.955, top * 0.45), (0.975, top * 0.05), (0.93, top * 0.12)]), fill=(40, 52, 74, 255))
    # 艙門線
    for x in ([0.86, 0.22] if not bizjet else [0.82]):
        d.line(pen([(x, top * 0.75), (x, bot * 0.2)]), fill=LINE + (255,), width=max(1, int(pen.L * 0.002)))

    # 近側機翼
    if bizjet:
        wing = [(0.52, bot * 0.55), (0.66, bot * 0.55), (0.50, 0.17), (0.45, 0.17)]
    else:
        span = 0.19 if wide else 0.165
        if gear:  # 停在地面時從側面看，機翼往後掠、不往下伸
            wing = [(0.47, bot * 0.55), (0.63, bot * 0.55), (0.30, bot + 0.035), (0.25, bot + 0.035)]
        else:
            wing = [(0.47, bot * 0.55), (0.63, bot * 0.55), (0.42, span), (0.37, span)]
    d.polygon(pen(wing), fill=(226, 232, 242, 255))
    d.line(pen([wing[0], wing[3]]), fill=LINE + (255,), width=max(1, int(pen.L * 0.002)))
    # 翼尖小翼
    tip = wing[3]
    d.polygon(pen([tip, (tip[0] + 0.05, tip[1]), (tip[0] + 0.035, tip[1] + 0.05)]), fill=accent + (255,))
    # 近側水平尾翼
    d.polygon(pen([(0.08, top * 0.3), (0.18, top * 0.2), (0.06, 0.08), (0.03, 0.08)]), fill=(226, 232, 242, 255))

    # 發動機
    if bizjet:
        eng = [(0.12, top * 0.9), (0.27, top * 0.9), (0.27, top * 0.9 - 0.06), (0.12, top * 0.9 - 0.06)]
        e = pen(eng)
        d.polygon(e, fill=(210, 216, 228, 255))
        d.polygon(pen([(0.25, top * 0.9), (0.28, top * 0.9), (0.28, top * 0.9 - 0.06), (0.25, top * 0.9 - 0.06)]), fill=(60, 66, 80, 255))
    else:
        el = 0.17 if wide else 0.13
        eh = 0.075 if wide else 0.06
        x0, y0 = 0.50, bot + 0.012
        nac = bez((x0, y0), (x0 - 0.01, y0 + eh / 2), (x0, y0 + eh)) + [(x0 + el, y0 + eh * 0.85), (x0 + el, y0 + eh * 0.15)]
        d.polygon(pen([(x0 + 0.04, bot * 0.8), (x0 + 0.09, bot * 0.8), (x0 + 0.08, y0 + 0.01), (x0 + 0.05, y0 + 0.01)]), fill=SHADE + (255,))
        d.polygon(pen(nac), fill=(232, 236, 244, 255))
        d.polygon(pen([(x0 + el, y0 + eh * 0.15), (x0 + el + 0.012, y0 + eh * 0.15), (x0 + el + 0.012, y0 + eh * 0.85), (x0 + el, y0 + eh * 0.85)]),
                  fill=(50, 58, 74, 255))
        d.polygon(pen([(x0 + 0.02, y0 + eh * 0.2), (x0 + el * 0.7, y0 + eh * 0.2), (x0 + el * 0.7, y0 + eh * 0.36), (x0 + 0.02, y0 + eh * 0.36)]),
                  fill=accent + (255,))
    if gear:
        for gx in (0.86, 0.5):
            a, b = pen.pt(gx, bot), pen.pt(gx, bot + 0.07)
            d.line([a, b], fill=(70, 76, 90, 255), width=max(2, int(pen.L * 0.006)))
            r = pen.L * 0.017
            d.ellipse([b[0] - r, b[1] - r, b[0] + r, b[1] + r], fill=(30, 32, 38, 255))
    # 航行燈
    for (x, y), col in [((0.0, top - 0.19), (255, 255, 255)), ((wing[3][0] + 0.02, wing[3][1]), (90, 255, 140))]:
        cx, cy = pen.pt(x, y)
        r = pen.L * 0.006
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col + (255,))


def draw_fighter(img, pen, accent):
    d = ImageDraw.Draw(img)
    GREY, DARK, LIGHT = (128, 140, 156), (86, 96, 112), (168, 178, 192)
    # 遠側垂直尾翼與機翼
    d.polygon(pen([(0.08, -0.03), (0.04, -0.2), (0.11, -0.2), (0.24, -0.03)]), fill=DARK + (255,))
    d.polygon(pen([(0.30, -0.01), (0.58, -0.01), (0.30, -0.13), (0.22, -0.13)]), fill=DARK + (255,))
    # 機身
    body = [(0.0, -0.035), (0.05, -0.045)] + bez((0.05, -0.045), (0.55, -0.06), (0.78, -0.03)) + \
           bez((0.78, -0.03), (0.92, -0.01), (1.0, 0.005)) + bez((1.0, 0.005), (0.9, 0.03), (0.7, 0.04)) + \
           [(0.25, 0.045), (0.0, 0.03)]
    d.polygon(pen(body), fill=GREY + (255,))
    d.polygon(pen([(0.0, 0.005), (0.95, 0.005), (0.9, 0.03), (0.7, 0.04), (0.25, 0.045), (0.0, 0.03)]), fill=DARK + (255,))
    # 進氣口
    d.polygon(pen([(0.52, 0.0), (0.66, 0.0), (0.66, 0.04), (0.5, 0.045)]), fill=(52, 58, 70, 255))
    # 座艙罩
    canopy = bez((0.62, -0.05), (0.72, -0.105), (0.84, -0.035))
    d.polygon(pen(canopy), fill=(70, 120, 170, 255))
    d.polygon(pen(bez((0.66, -0.065), (0.72, -0.095), (0.78, -0.06))), fill=(150, 200, 240, 180))
    # 近側機翼、尾翼
    d.polygon(pen([(0.28, 0.02), (0.6, 0.02), (0.30, 0.17), (0.2, 0.17)]), fill=LIGHT + (255,))
    d.polygon(pen([(0.0, 0.01), (0.14, 0.01), (0.02, 0.11), (-0.04, 0.11)]), fill=LIGHT + (255,))
    d.polygon(pen([(0.1, -0.04), (0.05, -0.22), (0.12, -0.22), (0.26, -0.045)]), fill=GREY + (255,))
    d.polygon(pen([(0.06, -0.17), (0.05, -0.22), (0.12, -0.22), (0.13, -0.17)]), fill=accent + (255,))
    # 機鼻細線、徽色條
    d.line(pen([(0.35, -0.02), (0.6, -0.02)]), fill=accent + (255,), width=max(2, int(pen.L * 0.006)))
    # 尾焰
    flame = Image.new("RGBA", img.size, (0, 0, 0, 0))
    fd = ImageDraw.Draw(flame)
    fd.polygon(pen([(0.0, -0.03), (0.0, 0.028), (-0.16, 0.0)]), fill=(255, 170, 80, 230))
    fd.polygon(pen([(0.0, -0.015), (0.0, 0.015), (-0.09, 0.0)]), fill=(255, 240, 200, 255))
    flame = flame.filter(ImageFilter.GaussianBlur(pen.L * 0.008))
    img.alpha_composite(flame)


def draw_helicopter(img, pen, accent):
    d = ImageDraw.Draw(img)
    BODY = (236, 240, 246)
    SHADE = (190, 200, 216)
    DARK = (60, 64, 74)
    lw = lambda k: max(2, int(pen.L * k))
    # 尾桁（漸細）與尾翼
    d.polygon(pen([(0.42, -0.07), (0.04, -0.035), (0.04, -0.012), (0.42, 0.02)]), fill=SHADE + (255,))
    d.polygon(pen([(0.42, -0.07), (0.04, -0.035), (0.04, -0.027), (0.42, -0.045)]), fill=accent + (255,))
    d.polygon(pen([(0.0, -0.13), (0.05, -0.13), (0.09, -0.02), (0.05, -0.0)]), fill=accent + (255,))
    d.polygon(pen([(0.1, -0.02), (0.18, -0.02), (0.16, 0.0), (0.09, 0.0)]), fill=SHADE + (255,))
    # 尾旋翼
    cx, cy = pen.pt(0.035, -0.06)
    r = pen.L * 0.06
    tr = Image.new("RGBA", img.size, (0, 0, 0, 0))
    ImageDraw.Draw(tr).ellipse([cx - r, cy - r, cx + r, cy + r], fill=(220, 226, 236, 90), outline=(220, 226, 236, 150), width=lw(0.004))
    img.alpha_composite(tr)
    # 機身
    body = bez((0.36, -0.02), (0.38, -0.15), (0.62, -0.15)) + bez((0.62, -0.15), (0.86, -0.15), (0.97, -0.03)) + \
           bez((0.97, -0.03), (1.0, 0.06), (0.86, 0.08)) + [(0.46, 0.08)] + bez((0.46, 0.08), (0.36, 0.07), (0.36, -0.02))
    d.polygon(pen(body), fill=BODY + (255,))
    d.polygon(pen([(0.37, 0.02), (0.98, 0.02), (0.95, 0.065), (0.86, 0.08), (0.46, 0.08), (0.38, 0.06)]), fill=SHADE + (255,))
    d.polygon(pen([(0.37, -0.005), (0.985, -0.005), (0.985, 0.018), (0.37, 0.018)]), fill=accent + (255,))
    # 擋風玻璃與側窗
    d.polygon(pen(bez((0.74, -0.135), (0.9, -0.13), (0.965, -0.03)) + [(0.8, -0.03)]), fill=(70, 120, 170, 255))
    d.polygon(pen([(0.56, -0.12), (0.72, -0.12), (0.72, -0.035), (0.56, -0.035)]), fill=(70, 120, 170, 255))
    d.line(pen([(0.53, -0.13), (0.53, 0.07)]), fill=(150, 160, 176, 255), width=lw(0.003))
    # 引擎罩
    d.polygon(pen(bez((0.42, -0.13), (0.5, -0.185), (0.68, -0.15))), fill=SHADE + (255,))
    # 起落橇
    for x in (0.5, 0.82):
        d.line(pen([(x, 0.075), (x - 0.03, 0.135)]), fill=DARK + (255,), width=lw(0.009))
    d.line(pen([(0.38, 0.135), (0.93, 0.135)]), fill=DARK + (255,), width=lw(0.012))
    d.line(pen([(0.93, 0.135), (0.97, 0.115)]), fill=DARK + (255,), width=lw(0.012))
    # 主旋翼桅與旋翼模糊
    d.line(pen([(0.6, -0.16), (0.6, -0.2)]), fill=DARK + (255,), width=lw(0.014))
    blur = Image.new("RGBA", img.size, (0, 0, 0, 0))
    bd = ImageDraw.Draw(blur)
    bd.line([pen.pt(0.05, -0.205), pen.pt(1.15, -0.2)], fill=(225, 230, 240, 160), width=lw(0.016))
    bd.line([pen.pt(0.2, -0.205), pen.pt(1.0, -0.2)], fill=(225, 230, 240, 200), width=lw(0.008))
    blur = blur.filter(ImageFilter.GaussianBlur(pen.L * 0.004))
    img.alpha_composite(blur)
    # 防撞燈
    cx, cy = pen.pt(0.43, -0.075)
    r = pen.L * 0.008
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(255, 80, 80, 255))


def draw_tower(img, accent, rnd):
    w, h = img.size
    d = ImageDraw.Draw(img)
    base_y = h * 0.8
    cx = w * 0.8
    shaft_w, cab_w = w * 0.045, w * 0.12
    TOWER, DARK = (214, 222, 234), (150, 162, 182)
    d.polygon([(cx - shaft_w, base_y), (cx + shaft_w, base_y), (cx + shaft_w * 0.75, h * 0.38), (cx - shaft_w * 0.75, h * 0.38)], fill=TOWER + (255,))
    d.polygon([(cx + shaft_w * 0.2, base_y), (cx + shaft_w, base_y), (cx + shaft_w * 0.75, h * 0.38), (cx + shaft_w * 0.1, h * 0.38)], fill=DARK + (255,))
    for i in range(6):
        yy = h * 0.44 + i * h * 0.055
        d.rectangle([cx - shaft_w * 0.15, yy, cx + shaft_w * 0.05, yy + h * 0.02], fill=(60, 74, 98, 255))
    d.polygon([(cx - cab_w * 0.7, h * 0.38), (cx + cab_w * 0.7, h * 0.38), (cx + cab_w, h * 0.3), (cx - cab_w, h * 0.3)], fill=TOWER + (255,))
    d.polygon([(cx - cab_w, h * 0.3), (cx + cab_w, h * 0.3), (cx + cab_w * 1.1, h * 0.2), (cx - cab_w * 1.1, h * 0.2)], fill=(64, 140, 190, 255))
    for i in range(7):
        x = cx - cab_w * 1.05 + i * cab_w * 2.1 / 6
        d.line([(x, h * 0.2), (x + (cx - x) * 0.05, h * 0.3)], fill=(40, 50, 70, 255), width=max(2, int(w * 0.003)))
    d.polygon([(cx - cab_w * 1.15, h * 0.2), (cx + cab_w * 1.15, h * 0.2), (cx + cab_w * 0.8, h * 0.16), (cx - cab_w * 0.8, h * 0.16)], fill=TOWER + (255,))
    d.rectangle([cx - cab_w * 0.8, h * 0.155, cx + cab_w * 0.8, h * 0.165], fill=accent + (255,))
    d.line([(cx, h * 0.16), (cx, h * 0.07)], fill=DARK + (255,), width=max(2, int(w * 0.004)))
    r = w * 0.006
    d.ellipse([cx - r, h * 0.07 - r, cx + r, h * 0.07 + r], fill=(255, 80, 80, 255))
    # 遠方起飛中的小客機
    pen = Pen(w * 0.56, h * 0.13, w * 0.15, -10)
    draw_airliner(img, pen, accent)


SCENES = ["narrowbody", "widebody", "fighter", "helicopter", "bizjet", "tower", "parked"]


def render_scene(scene, w, h, seed, accent, fx=0.64, scale=1.0):
    rnd = random.Random(seed)
    if scene == "fighter":
        pal = rnd.choice(["dawn", "day", "dusk"])
    elif scene in ("tower", "parked"):
        pal = rnd.choice(["dusk", "night", "dawn"])
    else:
        pal = rnd.choice(["dawn", "day", "dusk", "night"])
    img, _ = sky(w, h, pal, rnd)
    img = clouds(img, pal, rnd, band=(0.5, 0.68), count=4, alpha=150 if pal != "night" else 70)
    runway = scene == "tower" or (scene in ("narrowbody", "widebody", "bizjet") and rnd.random() < 0.35)
    img = ground(img, pal, rnd, runway=runway)

    plane = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    if scene == "tower":
        draw_tower(plane, accent, rnd)
    elif scene == "parked":
        # 停在機坪上的客機（停飛、停機待命、機隊閒置）
        L = w * 0.62 * scale
        apron = ImageDraw.Draw(img)
        y0 = h * 0.78
        for i in range(4):  # 機坪標線
            yy = y0 + (h - y0) * (0.25 + i * 0.22)
            apron.line([(0, yy), (w, yy)], fill=(214, 180, 60, 70), width=max(2, int(h * 0.004)))
        for lx in (0.12, 0.9):  # 機坪照明燈
            x = w * lx
            apron.line([(x, y0 - h * 0.25), (x, y0 + h * 0.05)], fill=(40, 46, 58, 255), width=max(3, int(w * 0.004)))
            glow = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            r = h * 0.09
            ImageDraw.Draw(glow).ellipse([x - r, y0 - h * 0.25 - r, x + r, y0 - h * 0.25 + r], fill=(255, 226, 170, 120))
            img = Image.alpha_composite(img, glow.filter(ImageFilter.GaussianBlur(h * 0.03)))
        draw_airliner(plane, Pen(w * fx, h * 0.9 - 0.135 * L, L, 0), accent, gear=True)
    elif scene == "fighter":
        draw_fighter(plane, Pen(w * (fx + 0.02), h * 0.42, w * 0.62 * scale, rnd.uniform(-14, -6)), accent)
    elif scene == "helicopter":
        draw_helicopter(plane, Pen(w * (fx + 0.04), h * 0.45, w * 0.5 * scale, rnd.uniform(-4, 4)), accent)
    else:
        L = {"widebody": 0.78, "bizjet": 0.5, "narrowbody": 0.68}[scene]
        draw_airliner(plane, Pen(w * fx, h * 0.42, w * L * scale, rnd.uniform(-13, -5)), accent,
                      wide=scene == "widebody", bizjet=scene == "bizjet")
    # 機體影子（讓剪影和背景分開）
    shadow = plane.split()[3].filter(ImageFilter.GaussianBlur(w * 0.01))
    sh = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    sh.putalpha(shadow.point(lambda v: v * 0.35))
    img = Image.alpha_composite(img, sh)
    img = Image.alpha_composite(img, plane)
    # 插畫顆粒質感
    noise = Image.effect_noise((w, h), 18).convert("L")
    grain = Image.merge("RGBA", (noise, noise, noise, noise.point(lambda v: 14)))
    return Image.alpha_composite(img, grain)


def pick_scene(title, category):
    t = title.upper()
    rules = [
        ("helicopter", ["直升機", "HELICOPTER", "黑鷹", "UH-", "AH-", "救護"]),
        ("fighter", ["戰機", "戰鬥機", "空軍", "F-", "J-", "殲", "幻象", "IDF", "FIGHTER", "隱形", "第六代", "第五代"]),
        ("bizjet", ["公務機", "私人飛機", "GULFSTREAM", "灣流", "BOMBARDIER", "龐巴迪"]),
        ("tower", ["塔台", "航管", "機場", "跑道", "ATC", "空域", "航廈", "民航局"]),
        ("widebody", ["A350", "A330", "A380", "777", "787", "747", "767", "長程", "廣體", "洲際", "越洋", "北美", "歐洲"]),
    ]
    for scene, kws in rules:
        if any(k in t for k in kws):
            return scene
    if category == "military":
        return "fighter"
    if category == "reg":
        return "tower"
    return "narrowbody"
