#!/usr/bin/env python3
"""
真航線 社群自動發文：把新文章貼到 Facebook 粉專、Threads、Instagram、X。

由 GitHub Actions（.github/workflows/social.yml）在新文章推上 main 後自動執行。
每個平台各自需要的 GitHub Secrets（沒設定的平台會自動略過）：
  Facebook 粉專：FB_PAGE_ID、FB_PAGE_TOKEN
  Threads：      THREADS_USER_ID、THREADS_TOKEN
  Instagram：    IG_USER_ID、IG_TOKEN（Unified login 的系統使用者權杖 EAA…，或 Instagram 登入權杖 IGAA…）
  X：            X_API_KEY、X_API_SECRET、X_ACCESS_TOKEN、X_ACCESS_SECRET

文章 front matter 可用的社群欄位（排程撰稿時會自動寫好）：
  social: |            # FB / Threads / IG 共用貼文（標題一行 + 兩小段摘要 + hashtag，不含網址）
  social_x: "..."      # X 專用短文（不含網址，約 100 字以內）
  social_image: URL    # IG 用的圖片（預設用內文第一張真實照片，沒有就用封面）
  social_credit: "..." # 照片出處（CC 授權照片必須標註），會加在 IG / FB 貼文最後
沒有 social 欄位時，會用 title + excerpt 自動組成。

本機測試（不會真的發文）：python3 scripts/social_post.py --dry-run _articles/news/xxx.md
"""
import base64, hashlib, hmac, json, os, re, secrets, sys, time, urllib.parse, urllib.request

SITE = "https://www.truecourse.tw"
GRAPH_FB = "https://graph.facebook.com/v25.0"
GRAPH_IG = "https://graph.instagram.com/v25.0"
GRAPH_TH = "https://graph.threads.net/v1.0"


# ── 讀文章 ───────────────────────────────────────
def parse_front_matter(path):
    text = open(path, encoding="utf-8").read()
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    if not m:
        raise SystemExit(f"{path} 沒有 front matter")
    fm, body = m.group(1), text[m.end():]
    data, key, block = {}, None, []
    lines = fm.split("\n")
    i = 0
    while i < len(lines):
        line = lines[i]
        mm = re.match(r"^([A-Za-z_]+):\s*(.*)$", line)
        if mm:
            key, val = mm.group(1), mm.group(2)
            if val in ("|", "|-", ">", ">-"):
                block = []
                i += 1
                while i < len(lines) and (lines[i].startswith("  ") or lines[i] == ""):
                    block.append(lines[i][2:] if lines[i].startswith("  ") else "")
                    i += 1
                data[key] = "\n".join(block).strip()
                continue
            val = re.sub(r"\s+#.*$", "", val) if not val.startswith('"') else val
            if len(val) >= 2 and val[0] == val[-1] and val[0] in "\"'":
                val = val[1:-1].replace('\\"', '"')
            data[key] = val.strip()
        i += 1
    return data, body


def article_url(path, fm):
    section = fm.get("section") or path.split("/")[-2]
    slug = os.path.splitext(os.path.basename(path))[0]
    return f"{SITE}/{section}/{slug}/"


def absolute(u):
    if not u:
        return ""
    return u if u.startswith("http") else SITE + (u if u.startswith("/") else "/" + u)


def article_plaintext(body, with_sources=True):
    """把文章內文轉成社群用的純文字：小標題改成【】、拿掉照片／圖表／影片／嵌入貼文，
    連結只留文字，「資料來源」改成一行媒體名稱。"""
    body = re.sub(r"<figure.*?</figure>", "", body, flags=re.S)
    body = re.sub(r"\{%.*?%\}", "", body, flags=re.S)
    parts = re.split(r"^##\s*資料來源\s*$", body, maxsplit=1, flags=re.M)
    main, src = parts[0], (parts[1] if len(parts) > 1 else "")
    main = re.sub(r"^#{2,4}\s*(.+?)\s*$", r"【\1】", main, flags=re.M)
    main = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", main)
    main = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", main)
    main = re.sub(r"<[^>]+>", "", main)
    main = re.sub(r"\*\*(.+?)\*\*", r"\1", main)
    main = re.sub(r"^\s*[-*]\s+", "・", main, flags=re.M)
    main = re.sub(r"\n{3,}", "\n\n", main).strip()
    names = []
    for m in re.finditer(r"\[([^\]]+)\]\(", src):
        n = re.split(r"[：:｜|—–-]", m.group(1))[0].strip()
        if n and n not in names:
            names.append(n)
    if names and with_sources:
        main += "\n\n資料來源：" + "、".join(names[:6])
    return main


def hashtags_of(social):
    tags = [ln.strip() for ln in (social or "").splitlines() if ln.strip().startswith("#")]
    return tags[-1] if tags else ""


def build_posts(path):
    fm, body = parse_front_matter(path)
    url = article_url(path, fm)
    text = fm.get("social") or f"{fm.get('title', '')}\n\n{fm.get('excerpt', '')}"
    credit = fm.get("social_credit", "")
    # IG 圖片：social_image → 內文第一張外部照片 → 封面
    img = fm.get("social_image")
    if not img:
        m = re.search(r'<img src="(https://[^"]+)"', body)
        img = m.group(1) if m else ""
        if img and not credit:
            cap = re.search(r"<figcaption>.*?照片：(.*?)</figcaption>", body[body.find(img):], re.S)
            if cap:
                credit = "照片：" + re.sub(r"<[^>]+>", "", cap.group(1)).strip()
    img = absolute(img or fm.get("image") or fm.get("thumb"))
    credit_line = f"\n\n{credit}" if credit else ""
    x_text = fm.get("social_x") or fm.get("title", "")
    # Instagram／FB 抓不到 thumb.wikimedia.org 的圖，一律換成 upload.wikimedia.org（同一張圖）
    if img:
        img = img.split("?")[0].replace("://thumb.wikimedia.org/", "://upload.wikimedia.org/")
    # 社群貼文寫完整文章：（標題）→ 全文 → hashtag → 照片出處（連結放留言）
    # 有圖卡時標題已經在圖卡上，貼文就不再寫標題；資料來源只放在網站文章
    has_card = "-card.jpg" in (fm.get("share_image") or "")
    if has_card:  # 圖卡上已經印了照片出處，貼文就不再重複
        credit_line = ""
    head = "" if has_card else f"{fm.get('title', '')}\n\n"
    full = article_plaintext(body, with_sources=False)
    tags = hashtags_of(fm.get("social"))
    tag_line = f"\n\n{tags}" if tags else ""
    long_post = f"{head}{full}{tag_line}{credit_line}"
    ig_tail = f"{tag_line}{credit_line}"
    ig_body = f"{head}{full}"
    if len(ig_body) + len(ig_tail) > 2150:  # IG 說明文字上限 2,200 字
        more = "\n\n（完整文章請點個人檔案連結）"
        cut = ig_body[:2150 - len(ig_tail) - len(more)]
        cut = cut[:cut.rfind("\n")] if "\n" in cut[-400:] else cut
        ig_body = cut.rstrip() + more
    else:
        ig_body += "\n\n完整文章：truecourse.tw（個人檔案連結）"
    # Threads：一則貼文只能有一個話題標籤，第一個 #標籤 會被轉成話題（不顯示 #）。
    # 所以 hashtag 不寫在內文，改用 topic_tag 參數放第一個標籤。
    th_lines = [ln for ln in text.splitlines() if not ln.strip().startswith("#")]
    if has_card and th_lines:  # 標題已經在圖卡上
        th_lines = th_lines[1:]
    th_text = re.sub(r"\n{3,}", "\n\n", "\n".join(th_lines)).strip()
    first_tag = tags.split()[0].lstrip("#") if tags else ""
    first_tag = re.split(r"[\s.&@!?,;:]", first_tag)[0][:50]
    return {
        "url": url,
        "title": fm.get("title", ""),
        "credit": credit,
        # FB：圖卡＋完整文章，文章連結放在第一則留言
        "facebook": long_post,
        # Threads：圖卡＋social 摘要（500 字上限），文章連結放在第一則回覆
        "threads": th_text[:500 - len(credit_line)] + credit_line,
        "threads_topic": first_tag,
        "instagram": ig_body + ig_tail,
        # 社群照片：優先用 scripts/ig_image.py 存到本站的副本（Meta 常抓不到 Wikimedia 的圖）
        "instagram_image": absolute(fm.get("share_image")) or img,
        # IG 只接受 4:5～1.91:1，比例不合時另裁一張，只給 IG 用
        "ig_image": absolute(fm.get("ig_image")) or absolute(fm.get("share_image")) or img,
        "x": f"{x_text}\n{url}",
        "og_image": absolute(fm.get("image", "")),
    }


# ── HTTP ─────────────────────────────────────────
def http(method, url, data=None, headers=None):
    body = urllib.parse.urlencode(data).encode() if isinstance(data, dict) else data
    req = urllib.request.Request(url, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"{e.code} {e.read().decode()[:500]}") from None


def wait_until_live(url, minutes=12, expect=""):
    """等 GitHub Pages 把文章（和新的預覽圖）部署上去，社群平台才抓得到正確的預覽圖。"""
    for _ in range(minutes * 4):
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                html = r.read().decode("utf-8", "ignore")
                if r.status == 200 and (not expect or expect in html or expect.replace("&", "&amp;") in html):
                    return True
        except Exception:
            pass
        time.sleep(15)
    return False


def wait_url_ok(url, minutes=10):
    for _ in range(minutes * 4):
        try:
            with urllib.request.urlopen(url, timeout=20) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        time.sleep(15)
    return False


# ── 各平台 ───────────────────────────────────────
def post_facebook(p):
    page, token = os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"]
    if not p["instagram_image"]:  # 沒有圖片時退回連結貼文
        r = http("POST", f"{GRAPH_FB}/{page}/feed", {"message": p["facebook"], "link": p["url"], "access_token": token})
        return r.get("id")
    try:
        r = http("POST", f"{GRAPH_FB}/{page}/photos",
                 {"url": p["instagram_image"], "message": p["facebook"], "published": "true", "access_token": token})
    except Exception as e:  # 圖片格式不被接受時，退回連結貼文，至少把文章發出去
        print(f"  Facebook 照片貼文失敗，改發連結貼文：{e}")
        r = http("POST", f"{GRAPH_FB}/{page}/feed", {"message": p["facebook"], "link": p["url"], "access_token": token})
        return r.get("id")
    post_id = r.get("post_id") or f'{page}_{r.get("id")}'
    try:  # 文章連結放在第一則留言
        http("POST", f"{GRAPH_FB}/{post_id}/comments", {"message": p["url"], "access_token": token})
    except Exception as e:
        print(f"  Facebook 留言連結失敗（貼文已發出）：{e}")
    return post_id


def _threads_publish(uid, token, data):
    c = http("POST", f"{GRAPH_TH}/{uid}/threads", {**data, "access_token": token})
    for _ in range(20):  # 等 Threads 處理完
        time.sleep(6)
        st = http("GET", f"{GRAPH_TH}/{c['id']}?fields=status,error_message&access_token={urllib.parse.quote(token)}")
        if st.get("status") == "FINISHED":
            break
        if st.get("status") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Threads 處理失敗：{st}")
    return http("POST", f"{GRAPH_TH}/{uid}/threads_publish", {"creation_id": c["id"], "access_token": token}).get("id")


def post_threads(p):
    uid, token = os.environ["THREADS_USER_ID"], os.environ["THREADS_TOKEN"]
    if not p["instagram_image"]:  # 沒有圖片時退回文字＋連結卡片
        return _threads_publish(uid, token, {"media_type": "TEXT", "text": p["threads"], "link_attachment": p["url"]})
    for attempt in range(3):  # Threads 偶爾抓圖失敗，等一下再試
        try:
            data = {"media_type": "IMAGE", "image_url": p["instagram_image"], "text": p["threads"]}
            if p.get("threads_topic"):
                data["topic_tag"] = p["threads_topic"]
            mid = _threads_publish(uid, token, data)
            break
        except Exception as e:
            if attempt == 2:
                raise
            print(f"  Threads 抓圖失敗，60 秒後重試：{e}")
            time.sleep(60)
    try:  # 文章連結放在第一則回覆（需要 threads_manage_replies 權限）
        _threads_publish(uid, token, {"media_type": "TEXT", "text": p["url"], "reply_to_id": mid})
    except Exception as e:
        print(f"  Threads 回覆連結失敗（貼文已發出，請確認權杖有 threads_manage_replies 權限）：{e}")
    return mid


def post_instagram(p):
    uid, token = os.environ["IG_USER_ID"], os.environ["IG_TOKEN"]
    # EAA 開頭＝Meta 商家（系統使用者）權杖，走 graph.facebook.com；IGAA 開頭＝Instagram 登入權杖
    GRAPH_IG = GRAPH_FB if token.startswith("EAA") else globals()["GRAPH_IG"]
    if not p["instagram_image"]:
        raise RuntimeError("沒有可用的圖片，IG 必須附圖")
    for attempt in range(3):  # Instagram 偶爾抓圖失敗，等一下再試
        try:
            c = http("POST", f"{GRAPH_IG}/{uid}/media",
                     {"image_url": p["ig_image"], "caption": p["instagram"], "access_token": token})
            break
        except Exception as e:
            if attempt == 2:
                raise
            print(f"  Instagram 抓圖失敗，60 秒後重試：{e}")
            time.sleep(60)
    for _ in range(20):
        s = http("GET", f"{GRAPH_IG}/{c['id']}?fields=status_code&access_token={urllib.parse.quote(token)}")
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"IG 圖片處理失敗：{s}")
        time.sleep(6)
    r = http("POST", f"{GRAPH_IG}/{uid}/media_publish", {"creation_id": c["id"], "access_token": token})
    return r.get("id")


def _oauth1_header(method, url, key, secret, token, token_secret):
    q = lambda s: urllib.parse.quote(str(s), safe="~")
    params = {"oauth_consumer_key": key, "oauth_nonce": secrets.token_hex(16),
              "oauth_signature_method": "HMAC-SHA1", "oauth_timestamp": str(int(time.time())),
              "oauth_token": token, "oauth_version": "1.0"}
    base = "&".join([method, q(url), q("&".join(f"{q(k)}={q(v)}" for k, v in sorted(params.items())))])
    sig = base64.b64encode(hmac.new(f"{q(secret)}&{q(token_secret)}".encode(), base.encode(), hashlib.sha1).digest()).decode()
    params["oauth_signature"] = sig
    return "OAuth " + ", ".join(f'{q(k)}="{q(v)}"' for k, v in sorted(params.items()))


def post_x(p):
    url = "https://api.x.com/2/tweets"
    auth = _oauth1_header("POST", url, os.environ["X_API_KEY"], os.environ["X_API_SECRET"],
                          os.environ["X_ACCESS_TOKEN"], os.environ["X_ACCESS_SECRET"])
    r = http("POST", url, json.dumps({"text": p["x"]}).encode(),
             {"Authorization": auth, "Content-Type": "application/json"})
    return (r.get("data") or {}).get("id")


PLATFORMS = [
    ("Facebook", ["FB_PAGE_ID", "FB_PAGE_TOKEN"], post_facebook),
    ("Threads", ["THREADS_USER_ID", "THREADS_TOKEN"], post_threads),
    ("Instagram", ["IG_USER_ID", "IG_TOKEN"], post_instagram),
    ("X", ["X_API_KEY", "X_API_SECRET", "X_ACCESS_TOKEN", "X_ACCESS_SECRET"], post_x),
]


def main(argv):
    dry = "--dry-run" in argv
    files = [a for a in argv if a.endswith(".md")]
    failed = False
    for path in files:
        p = build_posts(path)
        print(f"\n=== {path}\n網址：{p['url']}")
        if dry:
            for k in ("facebook", "threads", "instagram", "instagram_image", "x"):
                print(f"--- {k} ---\n{p[k]}")
            continue
        for u in {p["instagram_image"], p["ig_image"]}:  # 本站的社群照片剛推上去，等部署好
            if u and "truecourse.tw/" in u:
                wait_url_ok(u)
        if not wait_until_live(p["url"], expect=p["og_image"]):
            print("文章 10 分鐘內沒有上線，略過這篇")
            failed = True
            continue
        if not p["instagram_image"]:
            # 沒有照片也沒有圖卡：三個平台都不發（不發純文字貼文），修好照片後再手動重跑
            print("這篇沒有任何照片或圖卡，三個平台都先不發。補上照片後，到 Actions 用 Run workflow 指定這個檔案重發。")
            failed = True
            continue
        only = [x.strip().lower() for x in os.environ.get("ONLY", "").split(",") if x.strip()]
        for name, keys, fn in PLATFORMS:
            if only and name.lower() not in only:
                print(f"{name}：本次未選，略過")
                continue
            if not all(os.environ.get(k) for k in keys):
                print(f"{name}：未設定，略過")
                continue
            try:
                print(f"{name}：已發文 {fn(p)}")
            except Exception as e:  # 一個平台失敗不影響其他平台
                print(f"{name}：失敗 {e}")
                failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
