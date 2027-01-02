#!/usr/bin/env python3
"""
真航線 文章封面圖產生器
用法：
  python3 scripts/make_cover.py --title "文章標題" --category industry --slug 20261206-xxx [--date 2026-12-06]
  [--scene narrowbody|widebody|fighter|helicopter|bizjet|tower]（不填會依標題自動選）
輸出：assets/img/covers/<slug>.jpg（1200x630，適合首頁縮圖與 FB/LINE 分享預覽）
"""
import argparse, glob, hashlib, math, os, random, subprocess, sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from illustrations import render_scene, pick_scene, SCENES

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
    "stories": ("航空故事", (201, 161, 94)),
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


def make(title, category, slug, date="", scene=None):
    bold, reg = find_font(True), find_font(False)
    if not bold:
        sys.exit("找不到中文字型（Noto Sans CJK TC），無法產生封面")
    reg = reg or bold
    label, accent = CATS.get(category, ("航空新聞", (72, 201, 230)))

    # 原創插畫背景（2 倍解析度繪製再縮小，邊緣較平滑）
    sc = scene or pick_scene(title, category)
    seed = int(hashlib.md5(slug.encode()).hexdigest(), 16) % (2 ** 31)
    art = render_scene(sc, W * 2, H * 2, seed, accent, fx=0.77, scale=0.56)
    img = art.resize((W, H), Image.LANCZOS)
    # 左側漸層遮罩讓文字清楚
    mask = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    md = ImageDraw.Draw(mask)
    for x in range(0, 900):
        alpha = int(240 * max(0, 1 - x / 900) ** 0.7)
        md.line([(x, 0), (x, H)], fill=BG + (alpha,))
    for y in range(H - 150, H):
        alpha = int(200 * ((y - (H - 150)) / 150) ** 1.5)
        md.line([(0, y), (W, y)], fill=BG + (alpha,))
    img = Image.alpha_composite(img, mask)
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
    p.add_argument("--scene", choices=SCENES, help="插畫場景；不填會依標題自動選")
    a = p.parse_args()
    path = make(a.title, a.category, a.slug, a.date, a.scene)
    print("/" + os.path.relpath(path, ROOT))
