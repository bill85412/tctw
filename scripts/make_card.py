"""社群圖卡（1080×1350，4:5，FB／Threads／IG 通用）。

版面：上方實拍照片（漸層融入深藍底），下方大標題（第二行金色）、副標，底部照片出處與日期。

文章 front matter 可選欄位（自動寫新聞的流程會填）：
  card_title:    "第一行｜第二行"   圖卡大標，用 ｜ 分行，每行約 12 字內；沒填就用 title
  card_subtitle: "一句話副標"       24 字內；沒填就不放
  card_style:    photo（預設：上照片下標題）｜full（照片滿版、標題壓在照片上）｜frame（標題在上、照片加框在中）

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
        sf = regular(40)
        sub_lines = _wrap_at(d, _tokens(sub), sf, W - 2 * PAD - 28)[:2]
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
    card.paste(cover(photo.convert("RGB"), W, PHOTO_H), (0, 0))
    _gradient(card, [(0, 0), (PHOTO_H - 330, 0), (PHOTO_H, 255), (H, 255)])
    yf = _footer(card, fm, credit)
    _title_block(card, fm, yf - 40)
    return card


# ── 版型 2：full 整張照片滿版，標題直接壓在照片下緣（照片很有張力時用）──
def card_full(fm, photo, credit):
    card = cover(photo.convert("RGB"), W, H)
    _gradient(card, [(0, 0), (H - 640, 0), (H - 260, 215), (H, 245)])
    yf = _footer(card, fm, credit, line=False)
    _title_block(card, fm, yf - 30, top_limit=520, with_sub=bool(fm.get("card_subtitle")))
    return card


# ── 版型 3：frame 標題在上、照片在中（加細金框）、副標在下 ──────────────
def card_frame(fm, photo, credit):
    card = Image.new("RGB", (W, H), NAVY)
    d = ImageDraw.Draw(card)
    # 先量標題高度
    raw = fm.get("card_title") or fm.get("title", "")
    lines = [x.strip() for x in re.split(r"[｜|\n]", raw) if x.strip()]
    tf, tlines = fit_title(d, lines, W - 2 * PAD)
    lh = int(tf.size * 1.22)
    y = 110
    for i, ln in enumerate(tlines):
        color = GOLD_B if (len(tlines) > 1 and i == len(tlines) - 1) else WHITE
        d.text((PAD, y + i * lh), ln, font=tf, fill=color)
    y += len(tlines) * lh + 36
    sub = (fm.get("card_subtitle") or "").strip()
    yf = H - 80
    sub_h = 0
    if sub:
        sf = regular(40)
        sub_lines = _wrap_at(d, _tokens(sub), sf, W - 2 * PAD)[:2]
        sub_h = len(sub_lines) * 58 + 40
    pw = W - 2 * PAD
    avail = yf - 50 - sub_h - y
    ph_h = min(avail, int(pw / max(1.3, min(photo.width / photo.height, 1.6))))  # 盡量貼近原照片比例，少裁切
    y += (avail - ph_h) // 2
    ph = cover(photo.convert("RGB"), pw, ph_h)
    mask = Image.new("L", (pw, ph_h), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, pw, ph_h), radius=24, fill=255)
    d.rounded_rectangle((PAD - 4, y - 4, PAD + pw + 4, y + ph_h + 4), radius=28, fill=GOLD)
    card.paste(ph, (PAD, y), mask)
    if sub:
        yy = y + ph_h + 34
        for i, ln in enumerate(sub_lines):
            d.text((PAD, yy + i * 58), ln, font=sf, fill=WHITE)
    _footer(card, fm, credit, line=False)
    return card


STYLES = {"photo": card_photo, "full": card_full, "frame": card_frame}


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
