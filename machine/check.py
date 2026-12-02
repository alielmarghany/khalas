#!/usr/bin/env python3
"""Checks that this computer can run the khalas reel machine, and makes a 2-second test video.

    python3 machine/check.py           -> prints the report and saves machine/workspace/check-report.txt
Keys are reported as present or absent only, never their values.
"""
import json, os, shutil, subprocess, sys, tempfile, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
rows, fails = [], 0


def item(group, name, ok, note="", required=True):
    global fails
    status = "PASS" if ok else ("FAIL" if required else "INFO")
    fails += status == "FAIL"
    rows.append((group, f"[{status}] {name}" + (f"  ({note})" if note else "")))


def run(*cmd):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    except Exception:
        return None


def main():
    item("SYSTEM", "Python 3.9 or newer", sys.version_info >= (3, 9), sys.version.split()[0])
    free = shutil.disk_usage(HERE).free / 1e9
    item("SYSTEM", "Free disk space (3 GB or more)", free >= 3, f"{free:.0f} GB")
    n = run("node", "-v")
    item("TOOLS", "Node.js 18 or newer", bool(n and n.returncode == 0 and int(n.stdout.strip()[1:].split(".")[0]) >= 18), n.stdout.strip() if n else "missing")
    f = run("ffmpeg", "-hide_banner", "-encoders")
    item("TOOLS", "FFmpeg with H.264 and AAC", bool(f and "libx264" in f.stdout and "aac" in f.stdout))
    item("TOOLS", "FFmpeg loudness filter", bool(run("ffmpeg", "-hide_banner", "-filters") and "loudnorm" in run("ffmpeg", "-hide_banner", "-filters").stdout))
    for mod in ("numpy", "PIL"):
        try:
            __import__(mod); ok = True
        except ImportError:
            ok = False
        item("PYTHON", f"Package {mod}", ok, "" if ok else "pip install numpy pillow")
    pw = run("node", "-e", "require('playwright');console.log('ok')")
    item("TOOLS", "Playwright + Chromium", bool(pw and "ok" in pw.stdout), "" if pw and "ok" in pw.stdout else "npm i -g playwright && npx playwright install chromium")
    for p in ("engine/scene.html", "engine/scene.js", "engine/render.js", "engine/assets/cairo-arabic.woff2", "engine/assets/logo-ar.png",
              "make.py", "post.py", "ideas/outliers.py", "brand/voice.md"):
        item("KIT", f"File {p}", (HERE / p).exists())
    item("KIT", "Claude skill /machine", (HERE.parent / ".claude/skills/machine/SKILL.md").exists())
    (HERE / "workspace").mkdir(exist_ok=True)
    item("WORKSPACE", "Workspace is writable", os.access(HERE / "workspace", os.W_OK))
    item("WORKSPACE", "Watchlist for outliers", (HERE / "workspace/watchlist.txt").exists(), "machine/workspace/watchlist.txt", required=False)

    # test render: a 2-second draft project
    with tempfile.TemporaryDirectory() as d:
        proj = Path(d) / "check"; proj.mkdir()
        (proj / "spec.json").write_text(json.dumps({"slug": "check", "style": "cobalt", "tail": 0.6, "beats": [
            {"say": "تجربة", "show": {"type": "title", "text": "تجربة **خلّص**"}}]}, ensure_ascii=False))
        r = run(sys.executable, str(HERE / "make.py"), str(proj), "--draft")
        ok = bool(r and r.returncode == 0 and (proj / "out/final.mp4").exists())
        item("TEST RENDER", "Draft reel renders end to end (picture, sound, loudness)", ok, "" if ok else (r.stderr[-300:] if r else "did not run"))

    env = {}
    if (HERE / "workspace/.env").exists():
        for line in (HERE / "workspace/.env").read_text().splitlines():
            if "=" in line and not line.startswith("#"):
                k, v = line.split("=", 1); env[k.strip()] = bool(v.strip())
    for k in ("ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "IG_TOKEN", "IG_USER_ID", "PUBLIC_BASE_URL"):
        present = env.get(k) or bool(os.environ.get(k))
        item("KEYS", k, present, "present" if present else "absent", required=False)

    lines = ["=" * 70, "khalas reel machine: check report", "=" * 70,
             f"RESULT: {'READY' if not fails else 'FIX ' + str(fails) + ' ITEM(S)'}", f"Date: {time.strftime('%Y-%m-%d %H:%M')}", ""]
    last = None
    for g, l in rows:
        if g != last:
            lines.append(g); last = g
        lines.append("  " + l)
    lines += ["", "PASS = works. FAIL = must be fixed. INFO = optional.", "=" * 70]
    txt = "\n".join(lines)
    (HERE / "workspace/check-report.txt").write_text(txt + "\n")
    print(txt)
    sys.exit(1 if fails else 0)


if __name__ == "__main__":
    main()
