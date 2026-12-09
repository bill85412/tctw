"""把文章照片下載下來，做成社群圖卡（scripts/make_card.py，1080×1350）放到本站，
FB／Threads／IG 都發這張圖卡。做圖卡失敗時，退回只存照片本身。
另一個原因：Meta 的伺服器常常抓不到 Wikimedia 的圖片，放在本站比較穩。
原因：Meta 的伺服器常常抓不到 Wikimedia 的圖片（Threads、IG 會回「無法從這個網址擷取」）。

- <slug>.jpg     ：社群照片（寬度最多 1440px），front matter 寫入 share_image，FB／Threads 用
- <slug>-ig.jpg  ：只有在長寬比不在 4:5～1.91:1 時才產生，置中裁切，front matter 寫入 ig_image，IG 用
由 GitHub Actions 在發文前執行：python3 scripts/ig_image.py <文章檔> ...
"""
import io, os, re, sys, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from social_post import build_posts, parse_front_matter  # noqa: E402
from PIL import Image  # noqa: E402

MIN_R, MAX_R = 0.8, 1.91
UA = {"User-Agent": "TrueCourseBot/1.0 (https://www.truecourse.tw; social image cache)"}


def fetch(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def shrink(im):
    if im.width > 1440:
        im = im.resize((1440, round(im.height * 1440 / im.width)), Image.LANCZOS)
    return im


def set_field(text, key, value):
    if re.search(rf"^{key}:", text, re.M):
        return re.sub(rf"^{key}:.*$", f'{key}: "{value}"', text, count=1, flags=re.M)
    return re.sub(r"\A---\n", f'---\n{key}: "{value}"\n', text, count=1)


def process(path):
    fm, _ = parse_front_matter(path)
    if fm.get("share_image"):
        return False
    img_url = build_posts(path)["instagram_image"]
    if not img_url or "truecourse.tw/" in img_url:  # 沒圖，或本來就是本站的圖
        return False
    try:
        im = Image.open(io.BytesIO(fetch(img_url))).convert("RGB")
    except Exception as e:
        print(f"{path}：無法下載圖片（{e}），社群改用原網址")
        return False
    slug = os.path.splitext(os.path.basename(path))[0]
    os.makedirs("assets/img/social", exist_ok=True)
    try:  # 社群圖卡（4:5，IG 也直接能用）
        from make_card import make_card
        card = f"assets/img/social/{slug}-card.jpg"
        make_card(fm, im, card, credit=build_posts(path)["credit"])
        text = open(path, encoding="utf-8").read()
        text = set_field(text, "share_image", "/" + card)
        text = set_field(text, "ig_image", "/" + card)
        open(path, "w", encoding="utf-8").write(text)
        print(f"{path}：社群圖卡 → {card}")
        return True
    except Exception as e:
        print(f"{path}：圖卡製作失敗（{e}），改用照片")
    out = f"assets/img/social/{slug}.jpg"
    shrink(im).save(out, "JPEG", quality=88)
    text = open(path, encoding="utf-8").read()
    text = set_field(text, "share_image", "/" + out)
    w, h = im.size
    r = w / h
    msg = f"{path}：社群照片存到本站 {out}"
    if not (MIN_R <= r <= MAX_R):
        target = MAX_R if r > MAX_R else MIN_R
        if r > target:  # 太寬：裁左右
            nw = int(h * target)
            ig = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
        else:           # 太高：裁上下
            nh = int(w / target)
            ig = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
        ig_out = f"assets/img/social/{slug}-ig.jpg"
        shrink(ig).save(ig_out, "JPEG", quality=88)
        text = set_field(text, "ig_image", "/" + ig_out)
        msg += f"；原圖比例 {r:.2f} 不符合 Instagram，另裁 {target}:1 → {ig_out}"
    open(path, "w", encoding="utf-8").write(text)
    print(msg)
    return True


if __name__ == "__main__":
    for f in sys.argv[1:]:
        process(f)
