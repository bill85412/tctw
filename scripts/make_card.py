"""社群圖卡（1080×1350，4:5，FB／Threads／IG 通用）。

版面：上方實拍照片（漸層融入深藍底），左上分類標籤、右上 logo；
下方大標題（第二行金色）、副標、最多 3 個重點數字，底部品牌列與照片出處。

文章 front matter 可選欄位（自動寫新聞的流程會填）：
  card_title:    "第一行｜第二行"   圖卡大標，用 ｜ 分行，每行約 12 字內；沒填就用 title
  card_subtitle: "一句話副標"       24 字內；沒填就不放
  card_points:   ["255架|自有客機", "433具|航空引擎"]   最多 3 個，「數字|說明」；沒填就不放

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


def make_card(fm, photo, out_path, credit=""):
    card = Image.new("RGB", (W, H), NAVY)
    ph = cover(photo.convert("RGB"), W, PHOTO_H)
    card.paste(ph, (0, 0))

    # 漸層：照片下緣融入深藍，上緣略暗讓標籤看得清楚
    grad = Image.new("L", (1, H), 0)
    for y in range(H):
        if y < 150:
            a = int(110 * (1 - y / 150))
        elif y < PHOTO_H - 330:
            a = 0
        elif y < PHOTO_H:
            t = (y - (PHOTO_H - 330)) / 330
            a = int(255 * t ** 1.4)
        else:
            a = 255
        grad.putpixel((0, y), a)
    card.paste(Image.new("RGB", (W, H), NAVY), (0, 0), grad.resize((W, H)))
    d = ImageDraw.Draw(card)

    # 分類標籤
    label = CATS.get(fm.get("category", ""), "航空新聞")
    lf = heavy(34)
    tw = d.textlength(label, font=lf)
    d.rounded_rectangle((PAD, 56, PAD + tw + 44, 56 + 62), radius=10, fill=GOLD)
    d.text((PAD + 22, 56 + 31), label, font=lf, fill=NAVY, anchor="lm")

    # logo
    lp = os.path.join(ROOT, "assets/img/logo-dark.png")
    if os.path.exists(lp):
        lg = Image.open(lp).convert("RGBA")
        lg.thumbnail((120, 96))
        card.paste(lg, (W - PAD - lg.width, 40), lg)

    # 大標題
    raw = fm.get("card_title") or fm.get("title", "")
    lines = [s.strip() for s in re.split(r"[｜|\n]", raw) if s.strip()]
    tf, tlines = fit_title(d, lines, W - 2 * PAD)
    lh = int(tf.size * 1.22)
    pts = fm.get("card_points") or []
    if isinstance(pts, str):
        try:
            import json
            pts = json.loads(pts)
        except ValueError:
            pts = [x.strip(" \"'") for x in pts.strip("[]").split(",")]
    points = [p for p in pts if "|" in str(p)][:3]
    sub = (fm.get("card_subtitle") or "").strip()

    # 由下往上排：底部品牌列 → 重點數字 → 副標 → 標題
    y_footer = H - 110
    y = y_footer - 40
    if points:
        y -= 170
        y_points = y
    if sub:
        sf = regular(40)
        sub_lines = _wrap_at(d, _tokens(sub), sf, W - 2 * PAD - 28)[:2]
        y -= 44 + len(sub_lines) * 58
        y_sub = y + 18
    y_title = y - len(tlines) * lh
    y_title = max(y_title, 440)
    for i, ln in enumerate(tlines):
        color = GOLD_B if (len(tlines) > 1 and i == len(tlines) - 1) else WHITE
        d.text((PAD, y_title + i * lh), ln, font=tf, fill=color)

    if sub:
        yy = y_title + len(tlines) * lh + 24
        d.rectangle((PAD, yy + 8, PAD + 8, yy + len(sub_lines) * 58 - 8), fill=GOLD)
        for i, ln in enumerate(sub_lines):
            d.text((PAD + 28, yy + i * 58), ln, font=sf, fill=WHITE)

    if points:
        n = len(points)
        gap = 20
        bw = (W - 2 * PAD - gap * (n - 1)) / n
        nf, cf = heavy(60 if n < 3 else 52), regular(28)
        for i, p in enumerate(points):
            num, cap = [s.strip() for s in str(p).split("|", 1)]
            x0 = PAD + i * (bw + gap)
            d.rounded_rectangle((x0, y_points, x0 + bw, y_points + 150), radius=14,
                                fill=(17, 36, 61), outline=(52, 78, 110), width=2)
            while d.textlength(num, font=nf) > bw - 36 and nf.size > 30:
                nf = heavy(nf.size - 4)
            d.text((x0 + 22, y_points + 22), num, font=nf, fill=GOLD_B)
            d.text((x0 + 22, y_points + 104), cap[:14], font=cf, fill=DIM)

    # 底部品牌列：左邊品牌與日期，下一行照片出處
    d.line((PAD, y_footer - 18, W - PAD, y_footer - 18), fill=(40, 62, 92), width=2)
    bf = heavy(30)
    d.text((PAD, y_footer + 18), "真航線 TRUE COURSE", font=bf, fill=GOLD, anchor="lm")
    date = str(fm.get("date", ""))[:10].replace("-", ".")
    d.text((W - PAD, y_footer + 18), date, font=regular(26), fill=DIM, anchor="rm")
    if credit:
        cf2 = regular(21)
        c = credit
        while d.textlength(c, font=cf2) > W - 2 * PAD and len(c) > 10:
            c = c[:-2]
        if c != credit:
            c = c.rstrip("，, ") + "…"
        d.text((PAD, y_footer + 64), c, font=cf2, fill=DIM, anchor="lm")

    card.save(out_path, "JPEG", quality=90)
    return out_path


if __name__ == "__main__":
    from social_post import parse_front_matter
    fm, _ = parse_front_matter(sys.argv[1])
    make_card(fm, Image.open(sys.argv[2]), sys.argv[3], credit="照片：測試作者 / Wikimedia Commons，CC BY-SA 4.0")
    print(sys.argv[3])
