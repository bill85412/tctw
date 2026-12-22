"""社群圖卡（1080×1350，4:5，FB／Threads／IG 通用）。

版面：上方實拍照片（漸層融入深藍底），下方大標題（第二行金色）、副標，底部照片出處與日期。

文章 front matter 可選欄位（自動寫新聞的流程會填）：
  card_title:    "第一行｜第二行"   圖卡大標，用 ｜ 分行，每行約 12 字內；沒填就用 title
  card_subtitle: "一句話副標"       24 字內；沒填就不放
  card_style:    photo（預設：上照片下標題）｜full（照片滿版、標題壓在照片上）｜route（航線地圖，不放照片）
  card_route:    ["台中 RMQ > 東京成田 NRT"]；原定但沒飛的航段用 ".."：["舊金山 SFO .. 東京羽田 HND", "舊金山 SFO > 費爾班克斯 FAI"]

單獨測試：python3 scripts/make_card.py <文章檔> <照片檔> <輸出.jpg>
"""
import os, re, sys
from PIL import Image, ImageDraw, ImageFilter

sys.path.insert(0, os.path.dirname(__file__))
from make_cover import find_font, font, _tokens, _wrap_at, wrap  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1080, 1350
PHOTO_H = 820
NAVY = (10, 22, 38)
GOLD = (201, 161, 94)
GOLD_B = (224, 187, 118)
WHITE = (240, 244, 249)
DIM = (147, 166, 192)
CATS = {"industry": "產業動態", "military": "軍事要聞", "safety": "飛行安全", "reg": "法規更新"}
PAD = 64


def heavy(size):
    for name in ("Noto Sans CJK TC:black", "Noto Sans CJK TC:bold"):
        p = _match(name)
        if p:
            return font(p, size)
    return font(find_font(True), size)


def _match(q):
    import subprocess
    try:
        out = subprocess.run(["fc-match", "-f", "%{file}", q], capture_output=True, text=True).stdout.strip()
        return out if out and os.path.exists(out) and "CJK" in out else None
    except FileNotFoundError:
        return None


def regular(size):
    p = _match("Noto Sans CJK TC:medium") or find_font(False)
    return font(p, size)


def cover(im, w, h):
    r = max(w / im.width, h / im.height)
    im = im.resize((round(im.width * r), round(im.height * r)), Image.LANCZOS)
    x, y = (im.width - w) // 2, (im.height - h) // 2
    return im.crop((x, y, x + w, y + h))


def place(im, w, h, anchor=0.5, max_side_crop=0.03):
    """把照片放進 w×h，盡量不切掉飛機的頭尾。

    - 照片比框「窄」或差不多：照 cover 填滿（只會切掉上下的天空或地面）。
    - 照片比框「寬」很多（橫幅照片放進直式框）：如果 cover 會切掉左右各超過
      max_side_crop，就改成「寬度完整放進去」，上下空出來的部分用同一張照片
      模糊放大、壓暗後補滿，接縫做柔和漸層，飛機整架都在。
    anchor：照片在框裡的垂直位置（0＝貼上緣，1＝貼下緣）。
    """
    im = im.convert("RGB")
    r_cover = max(w / im.width, h / im.height)
    side_crop = (im.width * r_cover - w) / 2 / (im.width * r_cover)
    if side_crop <= max_side_crop:
        return cover(im, w, h)
    # 寬度完整放入
    nh = round(im.height * w / im.width)
    fg = im.resize((w, nh), Image.LANCZOS)
    # 背景：同一張照片模糊放大、壓暗
    small = cover(im, w // 6, h // 6).filter(ImageFilter.GaussianBlur(6))
    bg = small.resize((w, h), Image.BILINEAR)
    bg = Image.blend(bg, Image.new("RGB", (w, h), NAVY), 0.35)
    y = round((h - nh) * anchor)
    # 上下接縫羽化
    feather = min(90, nh // 6)
    mask = Image.new("L", (w, nh), 255)
    md = ImageDraw.Draw(mask)
    for i in range(feather):
        a = round(255 * (i + 1) / feather)
        if y > 0:
            md.line([(0, i), (w, i)], fill=a)
        if y + nh < h:
            md.line([(0, nh - 1 - i), (w, nh - 1 - i)], fill=a)
    bg.paste(fg, (0, y), mask)
    return bg


def fit_title(d, lines, max_w):
    """標題字級：有用 ｜ 分行時，優先讓每一行都不換行（字小一點也沒關係）；
    沒分行時自動平均斷成 2～3 行。"""
    if len(lines) > 1:
        for size in range(92, 62, -4):
            f = heavy(size)
            if all(d.textlength(ln, font=f) <= max_w for ln in lines):
                return f, lines
    text = "".join(lines) if len(lines) > 1 else lines[0]
    for size in range(92, 58, -4):
        f = heavy(size)
        out = wrap(d, text, f, max_w, 3)
        if len(out) <= 3 and all(d.textlength(x, font=f) <= max_w for x in out):
            return f, out
    return f, out[:3]


def _gradient(card, stops):
    """stops: [(y, alpha), ...] 由上到下，線性內插，疊一層深藍。"""
    grad = Image.new("L", (1, H), 0)
    for y in range(H):
        a = 0
        for (y0, a0), (y1, a1) in zip(stops, stops[1:]):
            if y0 <= y <= y1:
                t = (y - y0) / max(1, y1 - y0)
                a = int(a0 + (a1 - a0) * t ** 1.3)
                break
        grad.putpixel((0, y), max(0, min(255, a)))
    card.paste(Image.new("RGB", (W, H), NAVY), (0, 0), grad.resize((W, H)))


def _fit_sub(d, sub, max_w):
    """副標：盡量一行放完（字稍微縮小也可以）；放不下就平均分成兩行，避免最後一行只剩一兩個字。"""
    for size in (40, 38, 36, 34):
        f = regular(size)
        if d.textlength(sub, font=f) <= max_w:
            return f, [sub]
    f = regular(38)
    return f, wrap(d, sub, f, max_w, 2)[:2]


def _title_block(card, fm, bottom, top_limit=440, size_scale=1.0, with_sub=True):
    """在 bottom 之上由下往上排：副標 → 標題。回傳標題頂端 y。"""
    d = ImageDraw.Draw(card)
    raw = fm.get("card_title") or fm.get("title", "")
    lines = [s.strip() for s in re.split(r"[｜|\n]", raw) if s.strip()]
    if not lines:
        return bottom
    tf, tlines = fit_title(d, lines, W - 2 * PAD)
    if size_scale != 1.0:
        tf = heavy(int(tf.size * size_scale))
    lh = int(tf.size * 1.22)
    sub = (fm.get("card_subtitle") or "").strip() if with_sub else ""
    y = bottom
    if sub:
        sf, sub_lines = _fit_sub(d, sub, W - 2 * PAD - 28)
        y -= 44 + len(sub_lines) * 58
    y_title = max(y - len(tlines) * lh, top_limit)
    for i, ln in enumerate(tlines):
        color = GOLD_B if (len(tlines) > 1 and i == len(tlines) - 1) else WHITE
        d.text((PAD, y_title + i * lh), ln, font=tf, fill=color)
    if sub:
        yy = y_title + len(tlines) * lh + 24
        d.rectangle((PAD, yy + 8, PAD + 8, yy + len(sub_lines) * 58 - 8), fill=GOLD)
        for i, ln in enumerate(sub_lines):
            d.text((PAD + 28, yy + i * 58), ln, font=sf, fill=WHITE)
    return y_title


def _footer(card, fm, credit, line=True):
    d = ImageDraw.Draw(card)
    y_footer = H - 80
    if line:
        d.line((PAD, y_footer - 18, W - PAD, y_footer - 18), fill=(40, 62, 92), width=2)
    date = str(fm.get("date", ""))[:10].replace("-", ".")
    df = regular(26)
    d.text((W - PAD, y_footer + 30), date, font=df, fill=DIM, anchor="rm")
    if credit:
        cf2 = regular(22)
        room = W - 2 * PAD - d.textlength(date, font=df) - 30
        c = credit
        while d.textlength(c, font=cf2) > room and len(c) > 10:
            c = c[:-2]
        if c != credit:
            c = c.rstrip("，, ") + "…"
        d.text((PAD, y_footer + 30), c, font=cf2, fill=DIM, anchor="lm")
    return y_footer


# ── 版型 1：photo（預設）上方照片、下方深藍底標題與副標 ──────────────
def card_photo(fm, photo, credit):
    card = Image.new("RGB", (W, H), NAVY)
    photo = photo.convert("RGB")
    ph = PHOTO_H
    r_cover = max(W / photo.width, PHOTO_H / photo.height)
    if (photo.width * r_cover - W) / 2 / (photo.width * r_cover) > 0.03:
        # 橫幅照片：寬度完整放進去（不切機頭機尾），照片多高就用多高，下緣直接漸層進深藍
        ph = min(PHOTO_H, round(photo.height * W / photo.width))
        card.paste(photo.resize((W, ph), Image.LANCZOS), (0, 0))
    else:
        card.paste(cover(photo, W, PHOTO_H), (0, 0))
    _gradient(card, [(0, 0), (ph - 300, 0), (ph, 255), (H, 255)])
    yf = _footer(card, fm, credit)
    _title_block(card, fm, yf - 40)
    return card


# ── 版型 2：full 整張照片滿版，標題直接壓在照片下緣（照片很有張力時用）──
def card_full(fm, photo, credit):
    card = place(photo, W, H, anchor=0.30)
    _gradient(card, [(0, 0), (H - 640, 0), (H - 260, 215), (H, 245)])
    yf = _footer(card, fm, credit, line=False)
    _title_block(card, fm, yf - 30, top_limit=520, with_sub=bool(fm.get("card_subtitle")))
    return card


# ── 版型 3：route 航線地圖（新航線、航線異動、轉降、航班動態）──────────
def _parse_routes(fm):
    """card_route: ["台中 RMQ > 東京成田 NRT", "台中 RMQ > 沖繩 OKA"]"""
    import json
    raw = fm.get("card_route") or []
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = [raw]
    legs = []
    for r in raw:
        planned = ".." in str(r) or "⇢" in str(r)
        parts = [p.strip() for p in re.split(r"\s*(?:\.\.|⇢|>|→|－|—|-)\s*(?=\S*\s*\S*[A-Z]{3}\b)", str(r)) if p.strip()]
        pts = []
        for ptxt in parts:
            m = re.search(r"\b([A-Z]{3})\b", ptxt)
            if m:
                pts.append((m.group(1), ptxt.replace(m.group(1), "").strip() or m.group(1)))
        for a, b in zip(pts, pts[1:]):
            legs.append((a, b, planned))
    return legs


def _render_map(legs, size=(W, H), focus=(0.16, 0.56)):
    """用 Basemap 畫深色地圖、大圓航線與機場點，回傳 PIL 圖與每個機場的像素座標。"""
    import airportsdata
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from mpl_toolkits.basemap import Basemap

    db = airportsdata.load("IATA")
    codes = []
    for a, b, _ in legs:
        for c, _ in (a, b):
            if c not in codes:
                codes.append(c)
    coords = {c: (db[c]["lat"], db[c]["lon"]) for c in codes if c in db}
    if len(coords) < 2:
        raise ValueError("card_route 的機場代碼查不到")
    lons = [coords[c][1] for c in coords]
    if max(lons) - min(lons) > 180:  # 跨換日線
        lons = [x + 360 if x < 0 else x for x in lons]
        coords = {c: (la, lo + 360 if lo < 0 else lo) for c, (la, lo) in coords.items()}
    lats = [coords[c][0] for c in coords]
    lon0, lon1 = min(lons), max(lons)
    span = max(lon1 - lon0, 6)
    pad = span * 0.22
    llon, ulon = (lon0 + lon1) / 2 - span / 2 - pad, (lon0 + lon1) / 2 + span / 2 + pad

    import math
    def my(lat):
        return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
    def inv(y):
        return math.degrees(2 * math.atan(math.exp(y)) - math.pi / 2)
    xspan = math.radians(ulon - llon)
    yspan = xspan * size[1] / size[0]
    ylo, yhi = my(min(lats)), my(max(lats))
    # 讓機場落在畫面 focus 範圍（由上往下的比例）
    f0, f1 = focus
    pts_span = max(yhi - ylo, yspan * 0.05)
    if pts_span > yspan * (f1 - f0):
        yspan = pts_span / (f1 - f0)
        xspan = yspan * size[0] / size[1]
        mid = (llon + ulon) / 2
        llon, ulon = mid - math.degrees(xspan) / 2, mid + math.degrees(xspan) / 2
    ymid_pts = (ylo + yhi) / 2
    ytop = ymid_pts + yspan * ((f0 + f1) / 2)
    ybot = ytop - yspan
    llat, ulat = max(inv(ybot), -80), min(inv(ytop), 84)
    res = "i" if (ulon - llon) < 60 else "l"

    dpi = 100
    fig = plt.figure(figsize=(size[0] / dpi, size[1] / dpi), dpi=dpi)
    ax = fig.add_axes([0, 0, 1, 1])
    m = Basemap(projection="merc", llcrnrlon=llon, urcrnrlon=ulon, llcrnrlat=llat, urcrnrlat=ulat,
                resolution=res, ax=ax)
    ocean, land = "#0B1A2E", "#1B3858"
    m.drawmapboundary(fill_color=ocean, linewidth=0)
    m.fillcontinents(color=land, lake_color=ocean, zorder=1)
    m.drawcoastlines(color="#8FB3DB", linewidth=1.0, zorder=2)
    m.drawcountries(color="#4A6A92", linewidth=0.6, zorder=2)
    step = 10 if (ulon - llon) < 80 else 20
    m.drawparallels(range(-80, 90, step), color="#284567", linewidth=0.5, dashes=[1, 0], labels=[0] * 4, zorder=1.5)
    m.drawmeridians(range(-180, 540, step), color="#284567", linewidth=0.5, dashes=[1, 0], labels=[0] * 4, zorder=1.5)
    def gc(la1, lo1, la2, lo2, n=120):
        import numpy as np
        p1, l1, p2, l2 = map(math.radians, (la1, lo1, la2, lo2))
        a = np.array([math.cos(p1) * math.cos(l1), math.cos(p1) * math.sin(l1), math.sin(p1)])
        b = np.array([math.cos(p2) * math.cos(l2), math.cos(p2) * math.sin(l2), math.sin(p2)])
        om = math.acos(max(-1, min(1, float(a @ b))))
        out_la, out_lo, prev = [], [], None
        for t in np.linspace(0, 1, n):
            v = (math.sin((1 - t) * om) * a + math.sin(t * om) * b) / math.sin(om) if om > 1e-9 else a
            la, lo = math.degrees(math.asin(v[2])), math.degrees(math.atan2(v[1], v[0]))
            if prev is not None:
                while lo - prev > 180:
                    lo -= 360
                while lo - prev < -180:
                    lo += 360
            else:
                lo = lo + 360 if (lo < llon - 1) else lo
            prev = lo
            out_la.append(la)
            out_lo.append(lo)
        return out_lo, out_la
    for (ca, _), (cb, _), planned in legs:
        if ca in coords and cb in coords:
            (la1, lo1), (la2, lo2) = coords[ca], coords[cb]
            glo, gla = gc(la1, lo1, la2, lo2)
            xs, ys = m(glo, gla)
            # 短航線的大圓幾乎是直線，改成微彎的弧線比較好看
            (x1, y1), (x2, y2) = m(lo1, la1), m(lo2, la2)
            L = math.hypot(x2 - x1, y2 - y1)
            xspan_m = m(ulon, llat)[0] - m(llon, llat)[0]
            if L < xspan_m * 0.6:
                import numpy as np
                nx, ny = -(y2 - y1) / L, (x2 - x1) / L
                if ny < 0:
                    nx, ny = -nx, -ny
                cx, cy = (x1 + x2) / 2 + nx * L * 0.18, (y1 + y2) / 2 + ny * L * 0.18
                t = np.linspace(0, 1, 80)
                xs = (1 - t) ** 2 * x1 + 2 * (1 - t) * t * cx + t ** 2 * x2
                ys = (1 - t) ** 2 * y1 + 2 * (1 - t) * t * cy + t ** 2 * y2
            if planned:  # 原定航線：灰白虛線
                ax.plot(xs, ys, color="#B8C7DA", linewidth=2.6, alpha=0.8, zorder=3, linestyle=(0, (6, 5)))
                continue
            for lw, al in ((12, 0.10), (7, 0.20), (3, 1.0)):
                ax.plot(xs, ys, color="#E0BB76", linewidth=lw, alpha=al, zorder=3, solid_capstyle="round")
    px = {}
    for c, (la, lo) in coords.items():
        x, y = m(lo, la)
        for r, al in ((260, 0.18), (120, 0.35)):
            m.scatter([x], [y], s=r * 4, color="#E0BB76", alpha=al, zorder=4, linewidths=0)
        m.scatter([x], [y], s=150, color="#FFFFFF", edgecolors="#E0BB76", linewidths=3, zorder=5)
        X, Y = ax.transData.transform((x, y))
        px[c] = (X, size[1] - Y)
    fig.canvas.draw()
    import numpy as np
    img = Image.fromarray(np.asarray(fig.canvas.buffer_rgba())[:, :, :3])
    plt.close(fig)
    return img, px


def card_route(fm, photo, credit):
    legs = _parse_routes(fm)
    card, px = _render_map(legs)
    labels = {}
    for a, b, _ in legs:
        for c, name in (a, b):
            labels.setdefault(c, name)
    d = ImageDraw.Draw(card)
    taken = []
    taken += [(x - 16, y - 16, x + 16, y + 16) for x, y in px.values()]
    nf = heavy(38)

    def hit(r):
        return any(not (r[2] < t[0] or r[0] > t[2] or r[3] < t[1] or r[1] > t[3]) for t in taken)
    for c, (x, y) in sorted(px.items(), key=lambda kv: kv[1][1]):
        name = labels.get(c, c)
        txt = f"{name} {c}" if name != c else c
        tw = d.textlength(txt, font=nf)
        cands = [(x + 28, y - 25), (x - 28 - tw, y - 25), (x - tw / 2, y - 80), (x - tw / 2, y + 30),
                 (x + 28, y - 70), (x - 28 - tw, y - 70), (x + 28, y + 20), (x - 28 - tw, y + 20)]
        best = None
        for lx, ly in cands:
            r = (lx - 12, ly - 8, lx + tw + 12, ly + 52)
            if r[0] < 20 or r[2] > W - 20 or r[1] < 40:
                continue
            if not hit(r):
                best = (lx, ly, r)
                break
        if best is None:
            lx, ly = cands[0] if x + 28 + tw < W - 20 else cands[1]
            best = (lx, ly, (lx - 12, ly - 8, lx + tw + 12, ly + 52))
        lx, ly, r = best
        taken.append(r)
        d.rounded_rectangle(r, radius=10, fill=(10, 22, 38), outline=(52, 78, 110), width=2)
        d.text((lx, ly), txt, font=nf, fill=WHITE)
    _gradient(card, [(0, 0), (H - 560, 0), (H - 300, 230), (H, 250)])
    yf = _footer(card, fm, "地圖資料：GSHHG", line=False)
    _title_block(card, fm, yf - 30, top_limit=880)
    return card


STYLES = {"photo": card_photo, "full": card_full, "route": card_route}


def make_card(fm, photo, out_path, credit=""):
    style = (fm.get("card_style") or "photo").strip()
    fn = STYLES.get(style, card_photo)
    try:
        card = fn(fm, photo, credit)
    except Exception as e:  # 版型出錯就退回照片版型
        print(f"  圖卡版型 {style} 失敗（{e}），改用 photo 版型")
        card = card_photo(fm, photo, credit)
    card.save(out_path, "JPEG", quality=90)
    return out_path


if __name__ == "__main__":
    from social_post import parse_front_matter
    fm, _ = parse_front_matter(sys.argv[1])
    make_card(fm, Image.open(sys.argv[2]), sys.argv[3], credit="照片：測試作者 / Wikimedia Commons，CC BY-SA 4.0")
    print(sys.argv[3])
