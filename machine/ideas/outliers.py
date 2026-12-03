#!/usr/bin/env python3
"""Find outlier reels: posts that did far better than their own account's normal.

    python3 machine/ideas/outliers.py rank <reels.csv>   # from a CSV you export or paste
    python3 machine/ideas/outliers.py fetch              # from Instagram's API (needs IG_TOKEN + IG_USER_ID)

CSV columns: account,url,views,date,caption   (date = YYYY-MM-DD; views may be likes+comments if views are unknown)
fetch reads usernames (one per line) from machine/workspace/watchlist.txt. It uses Instagram's
business_discovery, which works for public Business/Creator accounts and returns likes and comments
(not views), so "times its normal" is measured on engagement.

Writes machine/workspace/ideas/outliers-<date>.md and .json, ranked by times-its-normal.
"""
import csv, json, os, statistics, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parents[1]
WS = HERE / "workspace"
MIN_X, MAX_AGE_DAYS = 3.0, 45


def load_env():
    env = WS / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def fetch():
    token, me = os.environ.get("IG_TOKEN", "proxy-injected"), os.environ.get("IG_USER_ID")
    if not me:
        sys.exit("fetch needs IG_USER_ID in machine/workspace/.env, and the Instagram token (see machine/README.md, 'Instagram').")
    names = [l.strip().lstrip("@") for l in (WS / "watchlist.txt").read_text().splitlines() if l.strip() and not l.startswith("#")]
    rows = []
    for name in names:
        fields = (f"business_discovery.username({name}){{username,followers_count,"
                  "media.limit(50){caption,media_product_type,like_count,comments_count,permalink,timestamp}}")
        url = f"https://graph.facebook.com/v21.0/{me}?" + urllib.parse.urlencode({"fields": fields})
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers={"Authorization": "Bearer " + token}), timeout=60) as r:
                bd = json.load(r)["business_discovery"]
        except Exception as e:  # private, personal account or a typo
            print(f"skip @{name}: {e}")
            continue
        for m in bd.get("media", {}).get("data", []):
            if m.get("media_product_type") != "REELS":
                continue
            rows.append({"account": name, "url": m["permalink"], "views": m.get("like_count", 0) + m.get("comments_count", 0),
                         "date": m["timestamp"][:10], "caption": (m.get("caption") or "")[:140],
                         "comments": m.get("comments_count", 0), "metric": "likes+comments"})
        time.sleep(1)
    return rows


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as f:
        return [{**r, "views": int(float(str(r["views"]).replace(",", "")))} for r in csv.DictReader(f)]


def rank(rows):
    by = {}
    for r in rows:
        by.setdefault(r["account"], []).append(r["views"])
    now = datetime.now(timezone.utc).date()
    out = []
    for r in rows:
        normal = statistics.median(by[r["account"]]) or 1
        age = (now - datetime.strptime(r["date"][:10], "%Y-%m-%d").date()).days
        x = r["views"] / normal
        if x >= MIN_X and age <= MAX_AGE_DAYS and len(by[r["account"]]) >= 5:
            out.append({**r, "normal": int(normal), "x": round(x, 1), "age_days": age})
    return sorted(out, key=lambda r: -r["x"])


def write(rows):
    d = time.strftime("%Y-%m-%d")
    (WS / "ideas").mkdir(parents=True, exist_ok=True)
    (WS / "ideas" / f"outliers-{d}.json").write_text(json.dumps(rows, ensure_ascii=False, indent=1), encoding="utf-8")
    md = [f"# Outlier report, {d}", "", f"{len(rows)} reels at {MIN_X:g}x their account's normal or more, posted in the last {MAX_AGE_DAYS} days.", "",
          "| # | Account | Times its normal | Views | Its normal | Age | Caption |", "|---|---|---|---|---|---|---|"]
    for i, r in enumerate(rows[:25], 1):
        cap = r.get("caption", "").replace("|", " ").replace("\n", " ")[:70]
        md.append(f"| {i} | [{r['account']}]({r['url']}) | {r['x']:g}x | {r['views']:,} | {r['normal']:,} | {r['age_days']} d | {cap} |")
    p = WS / "ideas" / f"outliers-{d}.md"
    p.write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md[:14]))
    print(f"\nwrote {os.path.relpath(p)}")


if __name__ == "__main__":
    load_env()
    if len(sys.argv) >= 3 and sys.argv[1] == "rank":
        write(rank(read_csv(sys.argv[2])))
    elif len(sys.argv) >= 2 and sys.argv[1] == "fetch":
        write(rank(fetch()))
    else:
        sys.exit(__doc__)
