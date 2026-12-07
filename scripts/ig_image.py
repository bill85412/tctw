"""Instagram 只接受長寬比 4:5（0.8）～1.91:1 的圖片。
文章照片比例不合時，置中裁切成最接近的合法比例，存到 assets/img/social/<slug>.jpg，
並在 front matter 加上 ig_image（只給 Instagram 用，FB／Threads 仍用原照片）。
由 GitHub Actions 在發文前執行：python3 scripts/ig_image.py <文章檔> ...
"""
import io, os, re, sys, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from social_post import build_posts, parse_front_matter  # noqa: E402
from PIL import Image  # noqa: E402

MIN_R, MAX_R = 0.8, 1.91


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "TrueCourseBot/1.0 (https://www.truecourse.tw)"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def process(path):
    fm, _ = parse_front_matter(path)
    if fm.get("ig_image"):
        return False
    img_url = build_posts(path)["instagram_image"]
    if not img_url:
        return False
    try:
        im = Image.open(io.BytesIO(fetch(img_url))).convert("RGB")
    except Exception as e:
        print(f"{path}：無法下載圖片（{e}），略過")
        return False
    w, h = im.size
    r = w / h
    if MIN_R <= r <= MAX_R:
        return False
    target = MAX_R if r > MAX_R else MIN_R
    if r > target:  # 太寬：裁左右
        nw = int(h * target)
        im = im.crop(((w - nw) // 2, 0, (w - nw) // 2 + nw, h))
    else:           # 太高：裁上下
        nh = int(w / target)
        im = im.crop((0, (h - nh) // 2, w, (h - nh) // 2 + nh))
    if im.width > 1440:
        im = im.resize((1440, round(im.height * 1440 / im.width)), Image.LANCZOS)
    slug = os.path.splitext(os.path.basename(path))[0]
    out = f"assets/img/social/{slug}.jpg"
    os.makedirs(os.path.dirname(out), exist_ok=True)
    im.save(out, "JPEG", quality=88)
    text = open(path, encoding="utf-8").read()
    text = re.sub(r"\A---\n", f'---\nig_image: "/{out}"\n', text, count=1)
    open(path, "w", encoding="utf-8").write(text)
    print(f"{path}：原圖比例 {r:.2f} 不符合 Instagram，已裁切成 {target}:1 → {out}")
    return True


if __name__ == "__main__":
    for f in sys.argv[1:]:
        process(f)
