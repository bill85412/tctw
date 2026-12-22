#!/usr/bin/env python3
"""
真航線 Reels 自動發布：把 reels/<日期> 分支裡的直式影片，到時間後發到 Facebook 粉專、Instagram、Threads、YouTube Shorts。

由 .github/workflows/reels.yml 執行，共用 social_post.py 的 GitHub Secrets。
影片不進 main：每天的影片放在獨立分支 reels/<日期>，發完兩天後自動刪除分支，網站 repo 不會變大。

分支內容：
  reels/<日期>/queue.json   [{"id","file","publish_at","caption","threads","topic","link"}, ...]
  reels/<日期>/<file>.mp4
  reels/<日期>/state.json   （程式自動寫入每支影片在各平台的結果）
queue.json 每一筆：
  publish_at  發布時間，含時區，例如 2026-12-23T18:10:00+08:00；到時間後的下一次執行才會發
  caption     FB、IG 說明文字（含 hashtag）
  threads     Threads 貼文（500 字內，不含 hashtag）
  title       YouTube 標題（100 字內）
  topic       Threads 話題（一個，不含 #）
  link        網站文章網址（選填），放在 FB 留言和 Threads 回覆
  test        true＝只測試上傳，不公開發布

每個平台最多發布一次：發布前先把狀態記為 publishing，結果不明時不會重發，避免重複貼文。
"""
import base64, datetime as dt, json, os, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from social_post import GRAPH_FB, GRAPH_IG, GRAPH_TH, http

REPO = os.environ.get("GITHUB_REPOSITORY", "bill85412/tctw")
API = f"https://api.github.com/repos/{REPO}"
# 只准發到這個 YouTube 頻道（避免發到同帳號的其他頻道）。留空＝只能測試，不會公開發布
YT_CHANNEL_ID = "UCZEJMi7q7qst80YwbXR1ZDg"  # 真航線 True Course
MAX_TRIES, EXPIRE_HOURS, KEEP_HOURS = 3, 12, 48
WAIT_HOURS = 5.7   # 一次執行最多等這麼久（GitHub 上限 6 小時）
q = urllib.parse.quote


def gh(method, path, data=None):
    req = urllib.request.Request(API + path, method=method, data=json.dumps(data).encode() if data else None,
                                 headers={"Authorization": f"Bearer {os.environ['GH_TOKEN']}",
                                          "Accept": "application/vnd.github+json", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read().decode() or "{}")
    except urllib.error.HTTPError as e:
        if e.code == 404 and method == "GET":
            return None
        raise RuntimeError(f"GitHub {e.code} {e.read().decode()[:300]}") from None


class State:
    """state.json，每次變更立即寫回分支。寫不進去就丟出例外，不會繼續發布。"""
    def __init__(self, branch, folder):
        self.branch, self.path = branch, f"/contents/{q(folder)}/state.json"
        f = gh("GET", f"{self.path}?ref={q(branch, safe='')}")
        self.sha = f["sha"] if f else None
        self.d = json.loads(base64.b64decode(f["content"])) if f else {}

    def get(self, rid, name):
        return self.d.get(rid, {}).get(name, {})

    def set(self, rid, name, **v):
        self.d.setdefault(rid, {})[name] = v
        body = {"message": f"Reels 狀態：{rid} {name} {v.get('status')}", "branch": self.branch,
                "content": base64.b64encode(json.dumps(self.d, ensure_ascii=False, indent=1).encode()).decode()}
        if self.sha:
            body["sha"] = self.sha
        self.sha = gh("PUT", self.path, body)["content"]["sha"]


def upload(url, token, data):
    return http("POST", url, data, {"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(len(data)),
                                    "Content-Type": "application/octet-stream"})


def wait(check, what, minutes=8):
    """check() 回傳 (完成?, 錯誤訊息或 None)。"""
    for _ in range(minutes * 6):
        ok, err = check()
        if ok:
            return
        if err:
            raise RuntimeError(f"{what} 處理失敗：{err}")
        time.sleep(10)
    raise RuntimeError(f"{what} 處理逾時")


# 每個 prepare_* 只上傳、不公開，回傳 publish()；publish() 才會真的發布並回傳貼文 ID
def prepare_facebook(r, mp4, url):
    page, tok = os.environ["FB_PAGE_ID"], os.environ["FB_PAGE_TOKEN"]
    s = http("POST", f"{GRAPH_FB}/{page}/video_reels", {"upload_phase": "start", "access_token": tok})
    vid = s["video_id"]
    if not upload(s["upload_url"], tok, mp4).get("success"):
        raise RuntimeError("Facebook 上傳失敗")

    def publish():
        x = http("POST", f"{GRAPH_FB}/{page}/video_reels",
                 {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                  "description": r["caption"], "access_token": tok})
        if not x.get("success"):
            raise RuntimeError(f"Facebook 發布結果不明：{x}")
        return vid
    return publish


def after_facebook(r, pid):
    http("POST", f"{GRAPH_FB}/{pid}/comments", {"message": r["link"], "access_token": os.environ["FB_PAGE_TOKEN"]})


def prepare_instagram(r, mp4, url):
    uid, tok = os.environ["IG_USER_ID"], os.environ["IG_TOKEN"]
    base = GRAPH_FB if tok.startswith("EAA") else GRAPH_IG
    args = {"media_type": "REELS", "caption": r["caption"], "share_to_feed": "true", "is_ai_generated": "true",
            "access_token": tok}

    # 用影片網址讓 Meta 來抓（2026/12 實測直接上傳 rupload 會回 ProcessingFailedError）
    c = http("POST", f"{base}/{uid}/media", {**args, "video_url": url})

    def check():
        s = http("GET", f"{base}/{c['id']}?fields=status_code,status&access_token={q(tok)}")
        return s.get("status_code") == "FINISHED", s if s.get("status_code") in ("ERROR", "EXPIRED") else None
    wait(check, "Instagram")
    return lambda: http("POST", f"{base}/{uid}/media_publish", {"creation_id": c["id"], "access_token": tok})["id"]


def _threads_container(data):
    uid, tok = os.environ["THREADS_USER_ID"], os.environ["THREADS_TOKEN"]
    c = http("POST", f"{GRAPH_TH}/{uid}/threads", {**data, "access_token": tok})["id"]

    def check():
        s = http("GET", f"{GRAPH_TH}/{c}?fields=status,error_message&access_token={q(tok)}")
        return s.get("status") == "FINISHED", s if s.get("status") in ("ERROR", "EXPIRED") else None
    wait(check, "Threads")
    return lambda: http("POST", f"{GRAPH_TH}/{uid}/threads_publish", {"creation_id": c, "access_token": tok})["id"]


def prepare_threads(r, mp4, url):
    d = {"media_type": "VIDEO", "video_url": url, "text": r["threads"][:500]}
    if r.get("topic"):
        d["topic_tag"] = r["topic"]
    return _threads_container(d)


def after_threads(r, pid):
    _threads_container({"media_type": "TEXT", "text": r["link"], "reply_to_id": pid})()


def prepare_youtube(r, mp4, url):
    tok = http("POST", "https://oauth2.googleapis.com/token",
               {"client_id": os.environ["YT_CLIENT_ID"], "client_secret": os.environ["YT_CLIENT_SECRET"],
                "refresh_token": os.environ["YT_REFRESH_TOKEN"], "grant_type": "refresh_token"})["access_token"]
    auth = {"Authorization": f"Bearer {tok}"}
    items = http("GET", "https://www.googleapis.com/youtube/v3/channels?part=snippet&mine=true", headers=auth).get("items") or []
    if len(items) != 1:
        raise RuntimeError("這組授權找不到 YouTube 頻道")
    cid, name = items[0]["id"], items[0]["snippet"]["title"]
    print(f"  YouTube 頻道：{name}（{cid}）")
    if not r.get("test") and cid != YT_CHANNEL_ID:
        raise RuntimeError(f"授權的頻道是「{name}」（{cid}），和程式指定的頻道不同，不發布")
    title = (r.get("title") or r["caption"].split("\n")[0]).replace("<", "").replace(">", "")[:100]
    meta = {"snippet": {"title": title, "description": r["caption"], "categoryId": "25",
                        "tags": [t[1:] for t in r["caption"].split() if t.startswith("#")],
                        "defaultLanguage": "zh-TW", "defaultAudioLanguage": "zh-TW"},
            "status": {"privacyStatus": "private" if r.get("test") else "public",
                       "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False}}  # 使用者 2026/12/22 指定為否（畫面為實拍與圖表，旁白為一般 AI 配音）
    req = urllib.request.Request(
        "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
        data=json.dumps(meta).encode(), method="POST",
        headers={**auth, "Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(len(mp4))})
    try:
        with urllib.request.urlopen(req, timeout=60) as x:
            session = x.headers["Location"]
    except urllib.error.HTTPError as e:
        raise RuntimeError(f"YouTube {e.code} {e.read().decode()[:300]}") from None

    def send():  # 上傳完成就等於發布，所以放在 publish 階段，每支只傳一次
        put = urllib.request.Request(session, data=mp4, method="PUT", headers={**auth, "Content-Type": "video/mp4"})
        with urllib.request.urlopen(put, timeout=600) as x:
            return json.loads(x.read())["id"]
    if r.get("test"):
        print(f"  YouTube 私人測試影片：https://studio.youtube.com/video/{send()}")
    return send


PLATFORMS = [
    ("Facebook", ["FB_PAGE_ID", "FB_PAGE_TOKEN"], prepare_facebook, after_facebook),
    ("Instagram", ["IG_USER_ID", "IG_TOKEN"], prepare_instagram, None),
    ("Threads", ["THREADS_USER_ID", "THREADS_TOKEN"], prepare_threads, after_threads),
    ("YouTube", ["YT_CLIENT_ID", "YT_CLIENT_SECRET", "YT_REFRESH_TOKEN"], prepare_youtube, None),
]
FINAL = ("done", "tested", "publishing", "unknown", "expired", "gave_up")


def run_reel(branch, folder, r, st, now):
    """回傳 False 表示這次有平台失敗。"""
    due = dt.datetime.fromisoformat(r["publish_at"])
    if now < due:
        return True
    todo = [p for p in PLATFORMS if all(os.environ.get(k) for k in p[1])
            and st.get(r["id"], p[0]).get("status") not in FINAL]
    if not todo:
        return True
    if now - due > dt.timedelta(hours=EXPIRE_HOURS):
        for p in todo:
            st.set(r["id"], p[0], status="expired")
        print(f"::warning::{r['id']} 超過 {EXPIRE_HOURS} 小時未發，已放棄（避免發舊聞）")
        return False
    url = f"https://raw.githubusercontent.com/{REPO}/{q(branch)}/{q(folder)}/{q(r['file'])}"
    with urllib.request.urlopen(url, timeout=120) as f:
        mp4 = f.read()
    ok = True
    for name, _, prepare, after in todo:
        tries = st.get(r["id"], name).get("tries", 0) + 1
        try:
            publish = prepare(r, mp4, url)
        except Exception as e:  # 還沒公開，下次執行可以安全重試
            ok = False
            st.set(r["id"], name, status="gave_up" if tries >= MAX_TRIES else "failed", tries=tries, error=str(e)[:300])
            print(f"::error::{r['id']} {name}：上傳失敗（第 {tries} 次）{e}")
            continue
        if r.get("test"):
            st.set(r["id"], name, status="tested")
            print(f"{r['id']} {name}：測試通過（已上傳並處理完成，沒有公開發布）")
            continue
        st.set(r["id"], name, status="publishing")
        try:
            pid = publish()
        except Exception as e:
            ok = False
            st.set(r["id"], name, status="unknown", error=str(e)[:300])
            print(f"::error::{r['id']} {name}：發布失敗或結果不明，為避免重複不自動重發，請到平台確認。{e}")
            continue
        st.set(r["id"], name, status="done", post_id=pid)
        print(f"{r['id']} {name}：已發布 {pid}")
        if after and r.get("link"):
            try:
                after(r, pid)
            except Exception as e:
                print(f"  {name} 連結留言失敗（影片已發布）：{e}")
    return ok


def pending(queue, st, now):
    """還有平台沒處理完、而且在等待範圍內的影片，回傳它們的發布時間。"""
    out = []
    for r in queue:
        due = dt.datetime.fromisoformat(r["publish_at"])
        if due - now < dt.timedelta(hours=WAIT_HOURS) and any(
                all(os.environ.get(k) for k in p[1]) and st.get(r["id"], p[0]).get("status") not in FINAL
                for p in PLATFORMS):
            out.append(due)
    return out


def one_pass():
    """處理所有分支一次，回傳 (是否全部成功, 還在等的發布時間)。每次都重讀 queue.json，改時間或刪分支會立即生效。"""
    ok, waiting = True, []
    for ref in gh("GET", "/git/matching-refs/heads/reels/") or []:
        now = dt.datetime.now(dt.timezone.utc)
        branch = ref["ref"].removeprefix("refs/heads/")
        folder = branch
        try:
            f = gh("GET", f"/contents/{q(folder)}/queue.json?ref={q(branch, safe='')}")
            if not f:
                print(f"{branch}：沒有 queue.json，略過")
                continue
            queue = json.loads(base64.b64decode(f["content"]))
            if not queue:
                continue
            st = State(branch, folder)
            for r in queue:
                ok = run_reel(branch, folder, r, st, now) and ok
            waiting += pending(queue, st, now)
            last = max(dt.datetime.fromisoformat(r["publish_at"]) for r in queue)
            if now - last > dt.timedelta(hours=KEEP_HOURS):
                gh("DELETE", f"/git/refs/heads/{q(branch)}")
                print(f"{branch}：已過期，刪除分支")
        except Exception as e:  # 一天的分支有問題，不影響其他天
            ok = False
            print(f"::error::{branch}：{e}")
    return ok, waiting


def main():
    # GitHub 的 schedule 常延遲數小時或不觸發，所以推送影片的那次執行會留著等到時間才發
    stop = dt.datetime.now(dt.timezone.utc) + dt.timedelta(hours=WAIT_HOURS)
    while True:
        ok, waiting = one_pass()
        now = dt.datetime.now(dt.timezone.utc)
        if not waiting or now >= stop:
            return 0 if ok else 1
        nxt = min(waiting)
        print(f"等待中，下一支 {nxt.astimezone(dt.timezone(dt.timedelta(hours=8))):%m/%d %H:%M}", flush=True)
        time.sleep(min(300, max(60 if nxt <= now else 5, (nxt - now).total_seconds() + 3)))


if __name__ == "__main__":
    sys.exit(main())
