#!/usr/bin/env python3
"""
真航線 文章封面圖產生器
用法：
  python3 scripts/make_cover.py --title "文章標題" --category industry --slug 20261206-xxx [--date 2026-12-06]
輸出：assets/img/covers/<slug>.jpg（1200x630，適合首頁縮圖與 FB/LINE 分享預覽）
"""
import argparse, glob, hashlib, math, os, random, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1200, 630
BG, SURFACE = (10, 22, 38), (17, 36, 61)
TEXT, DIM, GOLD = (233, 239, 246), (147, 166, 192), (201, 161, 94)

CATS = {
    # 小分類代碼: (中文, 強調色)
    "industry": ("產業動態", (72, 201, 230)),
    "military": ("軍事要聞", (95, 214, 154)),
    "safety": ("飛行安全", (232, 110, 90)),
    "reg": ("法規更新", (201, 161, 94)),
    "aerodynamics": ("飛行原理", (72, 201, 230)),
    "weather": ("航空氣象", (72, 201, 230)),
    "ifr": ("儀表飛行", (72, 201, 230)),
    "atc": ("航管通訊", (72, 201, 230)),
    "aircraft": ("機型解析", (72, 201, 230)),
    "concept": ("安全觀念", (232, 110, 90)),
    "accident": ("事故與調查", (232, 110, 90)),
    "human-factors": ("人因工程", (232, 110, 90)),
    "photography": ("航空攝影", (201, 161, 94)),
    "events": ("航空活動", (201, 161, 94)),
    "sim": ("模擬飛行", (201, 161, 94)),
}


def find_font(bold=True):
    names = ["NotoSansCJK-Bold.ttc", "NotoSansCJKtc-Bold.otf", "NotoSansTC-Bold"] if bold else \
            ["NotoSansCJK-Regular.ttc", "NotoSansCJK-Medium.ttc", "NotoSansCJKtc-Regular.otf", "NotoSansTC-Regular"]
    for d in ["/usr/share/fonts", "/usr/local/share/fonts", os.path.expanduser("~/.fonts"), os.path.join(ROOT, "scripts/fonts")]:
        for n in names:
            hits = glob.glob(os.path.join(d, "**", n + "*"), recursive=True)
            if hits:
                return hits[0]
    try:
        out = subprocess.run(["fc-match", "-f", "%{file}", "Noto Sans CJK TC:bold" if bold else "Noto Sans CJK TC"],
                             capture_output=True, text=True).stdout.strip()
        if out and os.path.exists(out):
            return out
    except FileNotFoundError:
        pass
    return None


def font(path, size):
    # .ttc 的第幾個字型才是繁中（TC）
    if path.endswith(".ttc"):
        for i in range(10):
            try:
                f = ImageFont.truetype(path, size, index=i)
                if "TC" in " ".join(f.getname()):
                    return f
            except OSError:
                break
    return ImageFont.truetype(path, size)


def _tokens(text):
    """英數字連在一起不拆開，中文一字一個"""
    import re
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9\-.,/&']*\s?|\s|.", text)


def _wrap_at(draw, toks, fnt, max_w):
    lines, cur = [], ""
    for t in toks:
        if cur and draw.textlength((cur + t).rstrip(), font=fnt) > max_w:
            lines.append(cur.rstrip())
            cur = t.lstrip()
        else:
            cur += t
    if cur.strip():
        lines.append(cur.rstrip())
    return lines


def wrap(draw, text, fnt, max_w, max_lines):
    toks = _tokens(text)
    lines = _wrap_at(draw, toks, fnt, max_w)
    n = len(lines)
    if 1 < n <= max_lines:
        # 讓每行長度平均，避免最後一行只剩一兩個字
        total = draw.textlength(text, font=fnt)
        w = total / n
        while w < max_w:
            trial = _wrap_at(draw, toks, fnt, w)
            if len(trial) <= n:
                lines = trial
                break
            w += 8
    if len(lines) > max_lines:
        lines = lines[:max_lines]
        while draw.textlength(lines[-1] + "…", font=fnt) > max_w:
            lines[-1] = lines[-1][:-1]
        lines[-1] += "…"
    return lines


def airliner(cx, cy, s, ang):
    """俯視客機剪影（多邊形點），s=機長的一半"""
    pts = [(0, -1.0), (0.06, -0.92), (0.07, -0.25), (0.95, 0.12), (0.95, 0.2), (0.07, 0.08),
           (0.055, 0.68), (0.34, 0.86), (0.34, 0.92), (0.03, 0.88), (0, 0.98)]
    full = pts + [(-x, y) for x, y in reversed(pts[1:-1])]
    a = math.radians(ang)
    return [(cx + (x * math.cos(a) - y * math.sin(a)) * s, cy + (x * math.sin(a) + y * math.cos(a)) * s) for x, y in full]


def make(title, category, slug, date=""):
    bold, reg = find_font(True), find_font(False)
    if not bold:
        sys.exit("找不到中文字型（Noto Sans CJK TC），無法產生封面")
    reg = reg or bold
    label, accent = CATS.get(category, ("航空新聞", (72, 201, 230)))
    rnd = random.Random(int(hashlib.md5(slug.encode()).hexdigest(), 16))

    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    # 漸層
    for y in range(H):
        t = y / H
        d.line([(0, y), (W, y)], fill=tuple(int(BG[i] * (1 - t) + SURFACE[i] * t) for i in range(3)))
    # 雷達同心圓 + 方位刻度（右側）
    ox, oy = 930 + rnd.randint(-40, 40), 300 + rnd.randint(-40, 40)
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    for r in range(70, 520, 70):
        ld.ellipse([ox - r, oy - r, ox + r, oy + r], outline=accent + (38,), width=2)
    for k in range(0, 360, 10):
        a = math.radians(k)
        r1, r2 = 420, 420 + (18 if k % 30 == 0 else 8)
        ld.line([(ox + r1 * math.sin(a), oy - r1 * math.cos(a)), (ox + r2 * math.sin(a), oy - r2 * math.cos(a))],
                fill=accent + (70,), width=2)
    # 航跡虛線
    ang = rnd.choice([30, 45, 60, -30, -45, 120, 135])
    a = math.radians(ang)
    for i in range(-14, 6):
        x1, y1 = ox + i * 40 * math.sin(a), oy - i * 40 * math.cos(a)
        x2, y2 = ox + (i * 40 + 22) * math.sin(a), oy - (i * 40 + 22) * math.cos(a)
        ld.line([(x1, y1), (x2, y2)], fill=GOLD + (120,), width=3)
    # 飛機
    plane = airliner(ox + 120 * math.sin(a), oy - 120 * math.cos(a), 120, ang)
    glow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(glow).polygon(plane, fill=accent + (160,))
    glow = glow.filter(ImageFilter.GaussianBlur(14))
    layer = Image.alpha_composite(layer, glow)
    ImageDraw.Draw(layer).polygon(plane, fill=TEXT + (255,))
    # 左側遮罩讓文字清楚
    mask = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md = ImageDraw.Draw(mask)
    for x in range(0, 820):
        alpha = int(235 * max(0, 1 - x / 820) ** 0.8)
        md.line([(x, 0), (x, H)], fill=BG + (alpha,))
    img = Image.alpha_composite(Image.alpha_composite(img.convert("RGBA"), layer), mask)
    d = ImageDraw.Draw(img)

    # 分類標籤
    f_tag = font(bold, 30)
    tw = d.textlength(label, font=f_tag)
    d.rounded_rectangle([70, 70, 70 + tw + 40, 70 + 54], radius=27, fill=accent)
    d.text((90, 97), label, font=f_tag, fill=BG, anchor="lm")
    # 標題
    f_title = font(bold, 62)
    lines = wrap(d, title, f_title, 700, 3)
    if len(lines) == 3:
        f_title = font(bold, 54)
        lines = wrap(d, title, f_title, 700, 3)
    y = 170
    for ln in lines:
        d.text((70, y), ln, font=f_title, fill=TEXT)
        y += int(f_title.size * 1.32)
    d.rectangle([70, y + 14, 170, y + 20], fill=GOLD)
    # 底部品牌列
    logo_p = os.path.join(ROOT, "assets/img/logo-dark.png")
    x = 70
    if os.path.exists(logo_p):
        lg = Image.open(logo_p).convert("RGBA")
        lg.thumbnail((70, 58))
        img.alpha_composite(lg, (x, H - 60 - lg.height // 2))
        x += lg.width + 16
    f_brand = font(bold, 30)
    d.text((x, H - 60), "真航線 TRUE COURSE", font=f_brand, fill=TEXT, anchor="lm")
    f_small = font(reg, 24)
    right = f"truecourse.tw{'  ·  ' + date if date else ''}"
    d.text((W - 60, H - 60), right, font=f_small, fill=DIM, anchor="rm")

    out_dir = os.path.join(ROOT, "assets/img/covers")
    os.makedirs(out_dir, exist_ok=True)
    out = os.path.join(out_dir, f"{slug}.jpg")
    img.convert("RGB").save(out, "JPEG", quality=86, optimize=True, progressive=True)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--title", required=True)
    p.add_argument("--category", required=True)
    p.add_argument("--slug", required=True)
    p.add_argument("--date", default="")
    a = p.parse_args()
    path = make(a.title, a.category, a.slug, a.date)
    print("/" + os.path.relpath(path, ROOT))
