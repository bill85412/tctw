#!/usr/bin/env python3
"""
真航線 自動補照片：文章裡沒有任何實拍照片時，從 Wikimedia Commons 找一張授權可用、和新聞相關的照片放進去。

由 GitHub Actions（social.yml）在發社群之前執行；GitHub 的伺服器可以直接連 Commons API。
需要文章 front matter 有：
  photo_query: "KLM Boeing 777-300ER|KLM Boeing 777|KLM Boeing 787"   # 英文關鍵字，用 | 分隔，越前面越優先
  photo_subject: "荷蘭皇家航空波音 777"                                  # 圖說用的中文主題
只接受 CC BY、CC BY-SA、CC0、公有領域；檔名必須包含關鍵字裡的每個詞，避免抓到無關照片。

用法：python3 scripts/find_photo.py _articles/news/xxx.md [...]
有修改的檔案會印出路徑；--dry-run 只顯示會選哪張。
"""
import json, re, sys, time, urllib.parse, urllib.request

API = "https://commons.wikimedia.org/w/api.php"
UA = "TrueCourseBot/1.0 (https://www.truecourse.tw; bill85412 on GitHub)"
OK_LICENSE = re.compile(r"^(cc[- ]by(-sa)?[- ][0-9.]+.*|cc0.*|public domain|pd.*)$", re.I)


def api(params, tries=6):
    """呼叫 Commons API。搜尋太忙（cirrussearch-too-busy-error）或被限速時會回傳 error，
    以前被當成「0 張符合」，現在會等一下重試，最後仍失敗就丟出錯誤。"""
    url = API + "?" + urllib.parse.urlencode({**params, "format": "json"})
    last = None
    for i in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA})
            with urllib.request.urlopen(req, timeout=30) as r:
                d = json.load(r)
            if "error" not in d:
                return d
            last = d["error"].get("code") or d["error"]
        except Exception as e:
            last = e
        wait = 15 * (i + 1)
        print(f"  Commons API 暫時無法使用（{last}），{wait} 秒後重試")
        time.sleep(wait)
    raise RuntimeError(f"Commons API 重試 {tries} 次仍失敗：{last}")


def strip_html(s):
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", s or "")).strip()


def norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def candidates(query):
    data = api({
        "action": "query", "generator": "search", "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": 6, "gsrlimit": 40, "prop": "imageinfo",
        "iiprop": "url|size|extmetadata", "iiurlwidth": 1280,
        "iiextmetadatafilter": "LicenseShortName|LicenseUrl|Artist|DateTimeOriginal|DateTime",
    })
    words = [norm(w) for w in query.split() if norm(w)]
    out = []
    for p in (data.get("query") or {}).get("pages", {}).values():
        ii = (p.get("imageinfo") or [{}])[0]
        m = ii.get("extmetadata") or {}
        title = p.get("title", "")
        lic = strip_html((m.get("LicenseShortName") or {}).get("value"))
        if not lic or not OK_LICENSE.match(lic) or re.search(r"\b(nc|nd)\b", lic, re.I):
            continue
        if not all(w in norm(title) for w in words):          # 檔名要包含所有關鍵字
            continue
        # 只要 JPEG 實拍照片：WebP／PNG／GIF 多半是地圖、圖表或繪圖，FB 也不接受 WebP
        if not re.search(r"\.jpe?g$", title, re.I):
            continue
        if re.search(r"logo|livery[ _]?drawing|seat[ _]?map|diagram|\bmap\b|chart|graph|infographic|transits", title, re.I):
            continue
        w, h = ii.get("width", 0), ii.get("height", 1)
        if w < 1000 or not (1.2 <= w / h <= 2.1):              # 夠大、橫式
            continue
        date = strip_html((m.get("DateTimeOriginal") or m.get("DateTime") or {}).get("value"))
        ym = re.search(r"(19|20)\d{2}", date)
        year = int(ym.group(0)) if ym else 0
        mm = re.search(r"(19|20)\d{2}[-/.年 ](\d{1,2})", date)
        out.append({
            "title": title, "url": (ii.get("thumburl") or ii.get("url") or "").split("?")[0].replace("://thumb.wikimedia.org/", "://upload.wikimedia.org/"), "page": ii.get("descriptionurl"),
            "license": lic, "license_url": strip_html((m.get("LicenseUrl") or {}).get("value")),
            "artist": strip_html((m.get("Artist") or {}).get("value"))[:80] or "Unknown",
            "year": year, "month": int(mm.group(2)) if mm and 1 <= int(mm.group(2)) <= 12 else 0,
            "score": year * 10 + min(w, 4000) / 1000,
        })
    return sorted(out, key=lambda c: -c["score"])


def front(text):
    m = re.match(r"^---\n(.*?)\n---\n", text, re.S)
    return (m.group(1), text[m.end():]) if m else ("", text)


def field(fm, key):
    m = re.search(rf'^{key}:\s*"?(.*?)"?\s*$', fm, re.M)
    return m.group(1).strip() if m else ""


def process(path, dry=False):
    text = open(path, encoding="utf-8").read()
    fm, body = front(text)
    if re.search(r'<img src="https?://(?!www\.truecourse\.tw)', body):
        print(f"{path}：已有實拍照片，略過")
        return False
    queries = [q.strip() for q in field(fm, "photo_query").split("|") if q.strip()]
    subject = field(fm, "photo_subject") or field(fm, "title")
    if not queries:
        print(f"{path}：沒有 photo_query，略過")
        return False
    pick = None
    for q in queries:
        try:
            c = candidates(q)
        except Exception as e:
            print(f"  查詢「{q}」失敗：{e}")
            continue
        print(f"  查詢「{q}」：{len(c)} 張符合")
        if c:
            pick = c[0]
            break
        time.sleep(1)
    if not pick:
        print(f"{path}：找不到符合條件的照片")
        return False
    when = f"{pick['year']} 年 {pick['month']} 月" if pick["month"] else (f"{pick['year']} 年" if pick["year"] else "")
    cap = f"{subject}（資料照{'，' + when if when else ''}）"
    lic_link = f'<a href="{pick["license_url"]}">{pick["license"]}</a>' if pick["license_url"] else pick["license"]
    fig = (f'<figure><img src="{pick["url"]}" alt="{subject}" loading="lazy"><figcaption>{cap}｜照片：'
           f'<a href="{pick["page"]}">{pick["artist"]} / Wikimedia Commons</a>，{lic_link}</figcaption></figure>')
    print(f"{path}：選用 {pick['title']}（{pick['license']}，{pick['artist']}）")
    if dry:
        return False
    # 放在第一段文字之後
    paras = body.split("\n\n")
    idx = next((i for i, p in enumerate(paras) if p.strip() and not p.lstrip().startswith(("#", "<"))), 0)
    paras.insert(idx + 1, fig)
    body = "\n\n".join(paras)
    # 預覽圖、縮圖改用照片（原本是插畫封面或空白時）
    for key in ("thumb", "image"):
        cur = field(fm, key)
        if not cur or "/assets/img/covers/" in cur:
            if re.search(rf"^{key}:", fm, re.M):
                fm = re.sub(rf"^{key}:.*$", f'{key}: "{pick["url"]}"', fm, count=1, flags=re.M)
            else:
                fm += f'\n{key}: "{pick["url"]}"'
    open(path, "w", encoding="utf-8").write(f"---\n{fm}\n---\n{body}")
    return True


if __name__ == "__main__":
    dry = "--dry-run" in sys.argv
    changed = [p for p in sys.argv[1:] if p.endswith(".md") and process(p, dry)]
    for p in changed:
        print("CHANGED", p)
