#!/usr/bin/env python3
"""The posting queue. Nothing is posted unless you approve it by its number.

    python3 machine/post.py list
    python3 machine/post.py approve 1 3          # only these two
    python3 machine/post.py publish [--trial]    # posts every approved item to Instagram as a Reel
                                                 # --trial posts it as a trial reel (shown to non-followers first)
    python3 machine/post.py checklist 2          # manual checklist for TikTok / YouTube Shorts / Instagram

Instagram publishing uses the official Instagram Graph API (Content Publishing). It needs, in
machine/workspace/.env:  IG_TOKEN, IG_USER_ID, PUBLIC_BASE_URL
Instagram downloads the video from a public URL, so final.mp4 must be reachable at
PUBLIC_BASE_URL/<project path>/out/final.mp4 (for example the site the repo deploys to).
"""
import json, os, sys, time, urllib.parse, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
Q = HERE / "workspace" / "queue.json"
GRAPH = "https://graph.facebook.com/v21.0"
DAILY_LIMIT = int(os.environ.get("POSTS_PER_DAY", "3"))


def load_env():
    env = HERE / "workspace" / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def load():
    return json.loads(Q.read_text()) if Q.exists() else {"next_id": 1, "items": []}


def save(d):
    Q.write_text(json.dumps(d, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def log(line):
    with open(HERE / "workspace" / "post-log.txt", "a", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M  ") + line + "\n")
    print(line)


def graph(path, params, method="POST"):
    # The token goes in a header: in the cloud session the proxy injects the real one.
    hdr = {"Authorization": "Bearer " + os.environ.get("IG_TOKEN", "proxy-injected")}
    data = urllib.parse.urlencode(params).encode()
    if method == "GET":
        req = urllib.request.Request(f"{GRAPH}/{path}?{data.decode()}", headers=hdr)
    else:
        req = urllib.request.Request(f"{GRAPH}/{path}", data=data, method="POST", headers=hdr)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise RuntimeError(e.read().decode(errors="ignore")[:400])


def publish_instagram(item, trial):
    proj = ROOT / item["project"]
    out = proj / "out"
    caption = (out / "caption.txt").read_text(encoding="utf-8").strip()
    video_url = os.environ["PUBLIC_BASE_URL"].rstrip("/") + "/" + item["project"] + "/out/final.mp4"
    params = {"media_type": "REELS", "video_url": video_url, "caption": caption, "share_to_feed": "true"}
    if trial:
        params["trial_params"] = json.dumps({"graduation_strategy": "MANUAL"})
    me = os.environ["IG_USER_ID"]
    c = graph(f"{me}/media", params)["id"]
    for _ in range(60):  # Instagram processes the upload first
        st = graph(c, {"fields": "status_code,status"}, "GET")
        if st.get("status_code") == "FINISHED":
            break
        if st.get("status_code") == "ERROR":
            raise RuntimeError(f"Instagram could not process the video: {st}")
        time.sleep(5)
    else:
        raise RuntimeError("Instagram is still processing after 5 minutes; try publish again later.")
    media = graph(f"{me}/media_publish", {"creation_id": c})["id"]
    link = graph(media, {"fields": "permalink"}, "GET").get("permalink", "")
    return media, link


def main():
    load_env()
    a = sys.argv[1:] or ["list"]
    d = load()
    if a[0] == "list":
        if not d["items"]:
            print("The queue is empty. Build a reel with machine/make.py first.")
        for it in d["items"]:
            posted = ", ".join(f"{k}: {v.get('link', v.get('id'))}" for k, v in it.get("posted", {}).items())
            print(f"{it['id']:>3}  {it['status']:<9} {it['title']}  ({it['project']}) {posted}")
    elif a[0] == "approve":
        ids = {int(x) for x in a[1:]}
        for it in d["items"]:
            if it["id"] in ids and it["status"] == "ready":
                it["status"] = "approved"; log(f"approved #{it['id']} {it['title']}")
        save(d)
    elif a[0] == "publish":
        for k in ("IG_USER_ID", "PUBLIC_BASE_URL"):
            if not os.environ.get(k):
                sys.exit(f"Missing {k} in machine/workspace/.env. Nothing was posted. Use 'checklist <id>' to post by hand.")
        trial = "--trial" in a
        today = time.strftime("%Y-%m-%d")
        done_today = sum(1 for it in d["items"] if it.get("posted", {}).get("instagram", {}).get("date") == today)
        for it in d["items"]:
            if it["status"] != "approved":
                continue
            if done_today >= DAILY_LIMIT:
                print(f"Daily limit of {DAILY_LIMIT} reached; the rest stay approved for tomorrow."); break
            try:
                media, link = publish_instagram(it, trial)
            except Exception as e:  # stop at the first problem
                it["status"] = "failed"; save(d); log(f"FAILED #{it['id']}: {e}"); sys.exit(1)
            it["posted"]["instagram"] = {"id": media, "link": link, "date": today, "trial": trial}
            it["status"] = "posted"; done_today += 1; save(d)
            log(f"posted #{it['id']} {it['title']} -> {link}")
    elif a[0] == "checklist":
        it = next(i for i in d["items"] if i["id"] == int(a[1]))
        out = ROOT / it["project"] / "out"
        print(f"""Post #{it['id']} by hand: {it['title']}
  video   : {out / 'final.mp4'}
  cover   : {out / 'cover.png'}
  caption : {out / 'caption.txt'}
  keyword : {out / 'comment-automation.md'}

Instagram: + → Reel → pick final.mp4 → Edit cover → upload cover.png → paste caption → Share.
           Then turn on the comment keyword automation from comment-automation.md.
TikTok   : + → Upload → final.mp4 → paste caption (first line + hashtags) → Post.
YouTube  : Create → Upload a Short → final.mp4 → title = first line of the caption → Publish.
Then run:  python3 machine/post.py mark {it['id']} <link>""")
    elif a[0] == "mark":
        it = next(i for i in d["items"] if i["id"] == int(a[1]))
        it["status"] = "posted"; it["posted"]["manual"] = {"link": a[2] if len(a) > 2 else "", "date": time.strftime("%Y-%m-%d")}
        save(d); log(f"marked #{it['id']} as posted by hand")
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
