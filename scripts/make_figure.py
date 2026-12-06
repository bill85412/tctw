#!/usr/bin/env python3
"""
真航線 內文插圖產生器（全部原創繪製，可放在文章段落之間）

三種圖：
1) 情境插畫（沒有文字，像雜誌插圖）
   python3 scripts/make_figure.py scene --scene parked --slug <slug> --n 1 [--accent 72,201,230]
   場景：narrowbody widebody fighter helicopter bizjet tower parked

2) 長條圖（單一數列，例如市占率變化、班次數、旅客量）
   python3 scripts/make_figure.py bars --slug <slug> --n 2 \
     --title "香料航空印度國內市占率" --subtitle "單位：%" \
     --data "2019:15,2026/1:3.9,2026/10:1" --source "資料來源：Reuters、Air Data News" [--decimals 1]

3) 重點數字卡（2～4 個關鍵數字）
   python3 scripts/make_figure.py stats --slug <slug> --n 3 \
     --title "數字看香料航空危機" \
     --data "6 架|可用飛機僅剩;68%|11 月航班取消比例;181 億盧比|2026 財年淨損" --source "資料來源：Reuters、Mint"

輸出：assets/img/figures/<slug>-<n>.jpg，並印出網站路徑。
放進文章（情境插畫圖說要寫「示意插畫」，避免讀者誤以為是照片）：
<figure><img src="/assets/img/figures/<slug>-1.jpg" alt="..." loading="lazy"><figcaption>……（真航線示意插畫）</figcaption></figure>
"""
import argparse, hashlib, os, sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from illustrations import render_scene, SCENES  # noqa: E402
from make_cover import find_font, font, _tokens, _wrap_at  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
W, H = 1200, 675
BG = (10, 22, 38)          # 網站底色 --bg
SURFACE = (17, 36, 61)     # --surface
GRID = (38, 56, 82)        # 比底色亮一階的細格線
TEXT, DIM, FAINT = (233, 239, 246), (147, 166, 192), (97, 116, 143)
CYAN, GOLD = (72, 201, 230), (201, 161, 94)


def out_path(slug, n):
    d = os.path.join(ROOT, "assets/img/figures")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, f"{slug}-{n}.jpg")


def save(img, slug, n):
    p = out_path(slug, n)
    img.convert("RGB").save(p, "JPEG", quality=86, optimize=True, progressive=True)
    print("/" + os.path.relpath(p, ROOT))


def seed_of(slug, n):
    return int(hashlib.md5(f"{slug}-{n}".encode()).hexdigest(), 16) % (2 ** 31)


# ── 1) 情境插畫 ─────────────────────────────────────
def scene(args):
    accent = tuple(int(x) for x in args.accent.split(","))
    img = render_scene(args.scene, W * 2, H * 2, seed_of(args.slug, args.n), accent, fx=0.5, scale=0.95)
    save(img.resize((W, H), Image.LANCZOS), args.slug, args.n)


# ── 共用：標題區與來源列 ─────────────────────────────
def frame(title, subtitle, source):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    bold, reg = find_font(True), find_font(False) or find_font(True)
    d.rectangle([0, 0, 8, H], fill=GOLD)
    d.text((60, 52), title, font=font(bold, 40), fill=TEXT)
    if subtitle:
        d.text((60, 108), subtitle, font=font(reg, 24), fill=DIM)
    foot = font(reg, 20)
    if source:
        d.text((60, H - 44), source, font=foot, fill=FAINT)
    d.text((W - 60, H - 44), "真航線 TRUE COURSE", font=font(bold, 20), fill=FAINT, anchor="ra")
    return img, d, bold, reg


def fmt(v, decimals):
    s = f"{v:,.{decimals}f}"
    return s.rstrip("0").rstrip(".") if "." in s else s


# ── 2) 長條圖（單一數列）──────────────────────────────
def bars(args):
    items = []
    for part in args.data.split(","):
        k, v = part.rsplit(":", 1)
        items.append((k.strip(), float(v)))
    img, d, bold, reg = frame(args.title, args.subtitle, args.source)
    left, right, top, bottom = 110, W - 70, 175, H - 120
    vmax = max(v for _, v in items) or 1
    # 乾淨的刻度
    import math
    raw = vmax / 4
    mag = 10 ** math.floor(math.log10(raw))
    step = min([1, 2, 2.5, 5, 10], key=lambda m: abs(m * mag - raw)) * mag
    top_val = step * math.ceil(vmax * 1.12 / step)
    f_tick, f_lab, f_val = font(reg, 22), font(reg, 24), font(bold, 30)
    t = 0
    while t <= top_val + 1e-9:
        y = bottom - (bottom - top) * t / top_val
        d.line([(left, y), (right, y)], fill=GRID, width=1)
        d.text((left - 14, y), fmt(t, args.decimals), font=f_tick, fill=FAINT, anchor="rm")
        t += step
    n = len(items)
    slot = (right - left) / n
    bw = min(64, slot * 0.42)
    for i, (k, v) in enumerate(items):
        cx = left + slot * (i + 0.5)
        y = bottom - (bottom - top) * v / top_val
        r = 6 if bottom - y > 12 else 0
        d.rounded_rectangle([cx - bw / 2, y, cx + bw / 2, bottom], radius=r, fill=CYAN,
                            corners=(True, True, False, False))
        d.text((cx, y - 12), fmt(v, args.decimals) + args.unit, font=f_val, fill=TEXT, anchor="mb")
        d.text((cx, bottom + 18), k, font=f_lab, fill=DIM, anchor="mt")
    d.line([(left, bottom), (right, bottom)], fill=FAINT, width=2)
    save(img, args.slug, args.n)


# ── 3) 重點數字卡 ───────────────────────────────────
def stats(args):
    items = [p.split("|", 1) for p in args.data.split(";")]
    img, d, bold, reg = frame(args.title, args.subtitle, args.source)
    n = len(items)
    gap = 28
    left, right, top, bottom = 60, W - 60, 180, H - 140
    cw = (right - left - gap * (n - 1)) / n
    for i, (num, label) in enumerate(items):
        x0 = left + i * (cw + gap)
        d.rounded_rectangle([x0, top, x0 + cw, bottom], radius=16, fill=SURFACE)
        d.rectangle([x0 + 28, top + 36, x0 + 76, top + 41], fill=CYAN)
        size = 92 if n <= 2 else (76 if n == 3 else 60)
        fnum = font(bold, size)
        while d.textlength(num.strip(), font=fnum) > cw - 56 and size > 36:
            size -= 4
            fnum = font(bold, size)
        d.text((x0 + 28, top + 80), num.strip(), font=fnum, fill=TEXT)
        flab = font(reg, 26)
        # 說明文字自動換行（英數字不拆開）
        y = top + 80 + size + 36
        for ln in _wrap_at(d, _tokens(label.strip()), flab, cw - 56):
            d.text((x0 + 28, y), ln, font=flab, fill=DIM)
            y += 38
    save(img, args.slug, args.n)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("scene", "bars", "stats"):
        s = sub.add_parser(name)
        s.add_argument("--slug", required=True)
        s.add_argument("--n", type=int, default=1)
        if name == "scene":
            s.add_argument("--scene", choices=SCENES, required=True)
            s.add_argument("--accent", default="72,201,230", help="塗裝主色 R,G,B")
        else:
            s.add_argument("--title", required=True)
            s.add_argument("--subtitle", default="")
            s.add_argument("--data", required=True)
            s.add_argument("--source", default="")
            s.add_argument("--unit", default="")
            s.add_argument("--decimals", type=int, default=1)
    a = p.parse_args()
    {"scene": scene, "bars": bars, "stats": stats}[a.cmd](a)
