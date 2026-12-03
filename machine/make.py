#!/usr/bin/env python3
"""Make one khalas reel from a project folder.

    python3 machine/make.py machine/projects/<slug>            # full build
    python3 machine/make.py machine/projects/<slug> --draft    # no voice credits: estimated timing, silent voice
    python3 machine/make.py machine/projects/<slug> --stills   # timeline + stills only (fast preview)

The project folder holds spec.json (see machine/projects/_template/spec.json).
Everything it makes goes to <project>/out/:
    voice.mp3, timeline.json, silent.mp4, mix.wav, final.mp4, cover.png,
    contact.png (one still per beat), caption.txt, comment-automation.md, build.json
"""
import base64, hashlib, json, math, os, re, subprocess, sys, time, urllib.request, wave
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ENGINE = HERE / "engine"
FPS, SR = 30, 48000
TARGET_LUFS = -14.0


def log(*a):
    print("·", *a, flush=True)


def load_env():
    env = HERE / "workspace" / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


# ---------------------------------------------------------------- voice
def voiceover(spec, out: Path, draft: bool, preview: bool = False):
    """Returns (chars, starts, ends) aligned to the joined script text."""
    text = " ".join(b["say"].strip() for b in spec["beats"])
    v = spec.get("voice", {})
    voice_id = v.get("voice_id") or os.environ.get("ELEVENLABS_VOICE_ID") or "TX3LPaxmHKxFdv7VOQHJ"
    model = v.get("model") or os.environ.get("ELEVENLABS_MODEL_ID") or "eleven_multilingual_v2"
    settings = {"stability": v.get("stability", 0.45), "similarity_boost": v.get("similarity", 0.8),
                "style": v.get("style", 0.25), "use_speaker_boost": True, "speed": v.get("speed", 1.05)}
    key = hashlib.sha1(json.dumps([text, voice_id, model, settings], ensure_ascii=False).encode()).hexdigest()[:16]
    cache = out / "alignment.json"
    mp3 = out / "voice.mp3"

    if v.get("provider") == "recording" and not draft:
        return recording(spec, out, text)  # free, so previews use the real timing too
    if draft or preview or v.get("provider") == "none":
        # ~13 characters a second for fast Egyptian Arabic; no audio.
        chars, starts, ends, t = [], [], [], 0.25
        for ch in text:
            d = 0.12 if ch in "،.؟!,?" else (0.03 if ch == " " else 1 / 13)
            chars.append(ch); starts.append(t); ends.append(t + d); t += d
        if mp3.exists():
            mp3.unlink()
        return text, chars, starts, ends

    if cache.exists() and mp3.exists():
        c = json.loads(cache.read_text())
        if c.get("key") == key:
            log("voice: cached, no credits spent")
            a = c["alignment"]
            return text, a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]

    log(f"voice: ElevenLabs {voice_id} ({len(text)} characters)")
    body = json.dumps({"text": text, "model_id": model, "voice_settings": settings}).encode()
    req = urllib.request.Request(
        f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}/with-timestamps?output_format=mp3_44100_128",
        data=body, method="POST",
        headers={"Content-Type": "application/json",
                 # In the cloud the proxy injects the real key; locally put it in machine/workspace/.env
                 "xi-api-key": os.environ.get("ELEVENLABS_API_KEY", "proxy-injected")})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            res = json.load(r)
    except urllib.error.HTTPError as e:
        sys.exit(f"ElevenLabs refused the voiceover ({e.code}): {e.read()[:300].decode(errors='ignore')}\n"
                 f"Run with --draft to build without a voice.")
    mp3.write_bytes(base64.b64decode(res["audio_base64"]))
    a = res.get("normalized_alignment") or res["alignment"]
    cache.write_text(json.dumps({"key": key, "alignment": res["alignment"]}, ensure_ascii=False))
    a = res["alignment"]
    return text, a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]


# Polishing chain for a voice Ali records himself (phone memo, WhatsApp voice note, any format).
POLISH = ("highpass=f=75,lowpass=f=14000,"
          "afftdn=nf=-28:tn=1,"                                   # learn the room noise and remove it
          "equalizer=f=250:t=q:w=1.2:g=-2,"                       # less boxy / muddy
          "equalizer=f=3200:t=q:w=1.0:g=2.5,"                     # clearer words
          "deesser=i=0.35,"
          "acompressor=threshold=-22dB:ratio=3:attack=4:release=90:makeup=3,"
          "alimiter=limit=0.9:level=false")
TIGHTEN = ("silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.08:"
           "stop_periods=-1:stop_duration=0.4:stop_threshold=-42dB:stop_silence=0.28")  # long pauses → 0.28 s


def recording(spec, out: Path, text):
    v = spec["voice"]
    src = (out.parent / v["file"]).resolve()
    if not src.exists():
        sys.exit(f"Recording not found: {src}. Put the file in the project folder and set voice.file to its name.")
    chain = POLISH + ("," + TIGHTEN if v.get("tighten", True) else "")
    if v.get("speed_up"):  # e.g. 1.08 to talk a little faster without changing pitch
        chain += f",atempo={float(v['speed_up']):.3f}"
    key = hashlib.sha1(src.read_bytes() + json.dumps([text, chain, v.get("speed_up")], ensure_ascii=False).encode()).hexdigest()[:16]
    cache, mp3 = out / "alignment.json", out / "voice.mp3"
    if cache.exists() and mp3.exists():
        c = json.loads(cache.read_text())
        if c.get("key") == key:
            log("voice: your recording, already polished and timed")
            a = c["alignment"]
            return text, a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]
    peak = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(src), "-af", "volumedetect", "-f", "null", "-"], capture_output=True, text=True).stderr
    if "max_volume: 0.0 dB" in peak:
        log("warning: the recording clips (too loud). Record a little further from the phone next time.")
    log("voice: polishing your recording (noise, EQ, de-ess, compression, tighter pauses)")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(src), "-af", chain + ",loudnorm=I=-16:TP=-1.5:LRA=7",
                    "-ac", "1", "-ar", "44100", "-b:a", "192k", str(mp3)], check=True)
    log("voice: timing every word to the script (ElevenLabs forced alignment)")
    r = subprocess.run(["curl", "-sS", "--fail-with-body", "https://api.elevenlabs.io/v1/forced-alignment",
                        "-H", "xi-api-key: " + os.environ.get("ELEVENLABS_API_KEY", "proxy-injected"),
                        "-F", f"file=@{mp3}", "--form-string", f"text={text}"], capture_output=True, text=True)
    if r.returncode:
        sys.exit("Word timing failed: " + (r.stdout or r.stderr)[:300])
    res = json.loads(r.stdout)
    chars = [c["text"] for c in res["characters"]]
    a = {"characters": chars, "character_start_times_seconds": [c["start"] for c in res["characters"]],
         "character_end_times_seconds": [c["end"] for c in res["characters"]]}
    loss = res.get("loss", 0)
    if loss > 1.0:
        log(f"warning: the recording does not match the script well (loss {loss:.2f}). Did you read it word for word?")
    cache.write_text(json.dumps({"key": key, "alignment": a, "loss": loss}, ensure_ascii=False))
    return text, a["characters"], a["character_start_times_seconds"], a["character_end_times_seconds"]


def timeline(spec, text, chars, starts, ends):
    # characters from the API line up 1:1 with the text we sent
    if "".join(chars) != text:
        log("warning: alignment text differs from script; mapping by position")
    n = len(chars)
    at = lambda i: starts[min(i, n - 1)]
    end_at = lambda i: ends[min(i, n - 1)]
    beats, words, pos = [], [], 0
    for bi, b in enumerate(spec["beats"]):
        say = b["say"].strip()
        s0, s1 = pos, pos + len(say) - 1
        beats.append({"i": bi, "speech0": round(at(s0), 3), "speech1": round(end_at(s1), 3)})
        for m in re.finditer(r"\S+", say):
            w0, w1 = pos + m.start(), pos + m.end() - 1
            words.append({"w": m.group(0), "t0": round(at(w0), 3), "t1": round(end_at(w1), 3), "beat": bi})
        pos += len(say) + 1
    tail = float(spec.get("tail", 1.2))
    duration = math.ceil((beats[-1]["speech1"] + tail) * FPS) / FPS
    for i, b in enumerate(beats):
        b["t0"] = 0.0 if i == 0 else round(max(0.0, b["speech0"] - 0.08), 3)
    for i, b in enumerate(beats):
        b["t1"] = beats[i + 1]["t0"] if i + 1 < len(beats) else duration
    return {"fps": FPS, "width": 1080, "height": 1920, "duration": duration, "beats": beats, "words": words}


# ---------------------------------------------------------------- sound
def read_audio(path: Path):
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", str(path), "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"],
                         check=True, capture_output=True).stdout
    return np.frombuffer(raw, dtype=np.float32).copy()


def sfx_times(spec, tl):
    pops, swooshes = [], []
    for b, t in zip(spec["beats"], tl["beats"]):
        s = b.get("show", {})
        if s.get("type") == "chat":
            msgs = s.get("messages") or [s]
            for j in range(len(msgs)):
                pops.append(t["t0"] + (t["t1"] - t["t0"]) * (j / len(msgs)) * 0.8)
        elif s.get("type") == "order":
            pops.append(t["t0"]); pops.append(t["t0"] + 0.12)
        elif t["i"] > 0:
            swooshes.append(t["t0"])
    return pops, swooshes


def music_bed(n, seed=7):
    """Soft, royalty-free pad: two-chord loop with a gentle pulse. Procedural, so no licence issues."""
    t = np.arange(n) / SR
    chords = [[220.0, 277.18, 329.63, 440.0], [196.0, 246.94, 293.66, 392.0], [174.61, 220.0, 261.63, 349.23], [196.0, 246.94, 293.66, 392.0]]
    bar = 2.0
    out = np.zeros(n, dtype=np.float64)
    idx = (t // bar).astype(int) % len(chords)
    for k in range(4):
        f = np.array([c[k] for c in chords])[idx]
        phase = 2 * np.pi * np.cumsum(f) / SR
        out += np.sin(phase) * (0.22 if k else 0.3)
    pulse = 0.55 + 0.45 * (0.5 + 0.5 * np.cos(2 * np.pi * t / (bar / 4)))
    kick_env = np.exp(-((t % (bar / 2)) * 18))
    kick = np.sin(2 * np.pi * 55 * t) * kick_env * 0.8
    out = out * pulse * 0.25 + kick * 0.35
    # smooth the edges of the chord changes
    edge = np.minimum(1, np.minimum((t % bar) / 0.03, (bar - t % bar) / 0.03))
    return (out * (0.7 + 0.3 * edge)).astype(np.float32)


def pop_sound():
    d = int(0.09 * SR); t = np.arange(d) / SR
    f = 900 + 900 * np.exp(-t * 40)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 45) * 0.5).astype(np.float32)


def swoosh_sound():
    d = int(0.35 * SR); t = np.arange(d) / SR
    rng = np.random.default_rng(3)
    noise = rng.standard_normal(d)
    # crude band-pass by differencing a smoothed signal
    sm = np.convolve(noise, np.ones(24) / 24, mode="same")
    env = np.sin(np.pi * t / t[-1]) ** 2
    return (sm * env * 0.35).astype(np.float32)


def mix(spec, tl, out: Path):
    n = int(tl["duration"] * SR)
    vo = np.zeros(n, np.float32)
    if (out / "voice.mp3").exists():
        v = read_audio(out / "voice.mp3")[:n]
        vo[:len(v)] = v
    if spec.get("music"):
        m = read_audio((out.parent / spec["music"]).resolve())
        m = m[int(float(spec.get("music_start", 0)) * SR):]
        m = m / (np.sqrt(np.mean(m ** 2)) + 1e-9) * 0.18  # same level whatever the track's mastering
        m = np.tile(m, int(np.ceil(n / max(1, len(m)))))[:n]
    else:
        m = music_bed(n)
    # duck music under the voice
    env = np.convolve(np.abs(vo), np.ones(int(0.15 * SR)) / int(0.15 * SR), mode="same")
    duck = 1 - 0.6 * np.clip(env / (env.max() + 1e-9) * 4, 0, 1)
    fade = np.minimum(1, np.minimum(np.arange(n) / (0.3 * SR), (n - np.arange(n)) / (0.8 * SR)))
    # music_level: built-in bed default 0.16; a music file is normalised first, default 0.45 (0.6+ = more energy)
    level = float(spec.get("music_level", 0.45 if spec.get("music") else 0.16))
    duck = 1 - float(spec.get("music_duck", 0.6)) * (1 - duck) / 0.6
    bus = vo * 1.0 + m * level * duck * fade
    pops, swooshes = sfx_times(spec, tl)
    for times, snd, g in ((pops, pop_sound(), 0.5), (swooshes, swoosh_sound(), 0.35)):
        for tt in times:
            i = int(tt * SR)
            if 0 <= i < n:
                k = min(len(snd), n - i); bus[i:i + k] += snd[:k] * g
    bus = np.clip(bus, -1, 1)
    raw = out / "mix-raw.wav"
    with wave.open(str(raw), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((bus * 32767).astype("<i2").tobytes())
    # two-pass loudness to -14 LUFS, true peak -1.5 dB
    meas = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(raw), "-af", f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                          capture_output=True, text=True).stderr
    j = json.loads(meas[meas.rindex("{"):meas.rindex("}") + 1])
    af = (f"loudnorm=I={TARGET_LUFS}:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
          f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(raw), "-af", af, "-ar", str(SR), "-ac", "2", str(out / "mix.wav")], check=True)
    # loudnorm falls back to dynamic mode when peaks are high; trim the rest with gain + limiter
    for _ in range(3):
        diff = TARGET_LUFS - loudness(out / "mix.wav")
        if abs(diff) < 0.4:
            break
        tmp = out / "mix-tmp.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(out / "mix.wav"), "-af",
                        f"volume={diff:.2f}dB,alimiter=limit=0.84:level=false", "-ar", str(SR), str(tmp)], check=True)
        tmp.replace(out / "mix.wav")
    raw.unlink()


def loudness(path: Path):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-af", "loudnorm=print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(json.loads(e[e.rindex("{"):e.rindex("}") + 1])["input_i"])


# ---------------------------------------------------------------- text files
def write_texts(spec, out: Path):
    ca = spec.get("comment_automation", {})
    kw = ca.get("keyword", "")
    caption = spec.get("caption", "").strip()
    tags = " ".join(spec.get("hashtags", []))
    (out / "caption.txt").write_text(f"{caption}\n\n{tags}\n".strip() + "\n", encoding="utf-8")
    if kw:
        lines = [f"# Comment keyword automation: {spec['slug']}", "",
                 f"**Keyword:** {kw}", "",
                 "**Public replies (rotate them):**"] + [f"{i + 1}. {r}" for i, r in enumerate(ca.get("public_replies", []))] + [
                 "", "**DM message:**", "", ca.get("dm", ""), "",
                 f"**Button label:** {ca.get('button', 'احجز مكانك')}",
                 f"**Button link:** {ca.get('link', 'https://khalas-app.vercel.app')}", "",
                 "Set it up in ManyChat (or Instagram's own auto-reply): Automation → New → Instagram → 'User comments on your post',",
                 "pick this reel, keyword = the word above, then add the public reply and the DM with the button."]
        (out / "comment-automation.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def contact_sheet(out: Path, tl):
    from PIL import Image, ImageDraw
    files = sorted((out / "stills").glob("t*.png"), key=lambda p: float(p.stem[1:]))
    if not files:
        return
    w, h, cols = 270, 480, 6
    rows = math.ceil(len(files) / cols)
    sheet = Image.new("RGB", (cols * w, rows * (h + 30)), "white")
    d = ImageDraw.Draw(sheet)
    for i, f in enumerate(files):
        im = Image.open(f).convert("RGB").resize((w, h))
        x, y = (i % cols) * w, (i // cols) * (h + 30)
        sheet.paste(im, (x, y)); d.text((x + 6, y + h + 6), f.stem, fill="black")
    sheet.save(out / "contact.png")


# ---------------------------------------------------------------- queue
def enqueue(spec, proj: Path, out: Path):
    q = HERE / "workspace" / "queue.json"
    data = json.loads(q.read_text()) if q.exists() else {"next_id": 1, "items": []}
    rel = os.path.relpath(proj, HERE.parent)
    for it in data["items"]:
        if it["project"] == rel:
            it.update(status="ready" if it["status"] in ("ready", "failed") else it["status"], built=time.strftime("%Y-%m-%d %H:%M"))
            break
    else:
        data["items"].append({"id": data["next_id"], "project": rel, "title": spec.get("title", spec["slug"]),
                              "status": "ready", "built": time.strftime("%Y-%m-%d %H:%M"), "posted": {}})
        data["next_id"] += 1
    q.parent.mkdir(exist_ok=True)
    q.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    load_env()
    proj = Path(sys.argv[1]).resolve()
    draft, stills_only = "--draft" in sys.argv, "--stills" in sys.argv
    spec = json.loads((proj / "spec.json").read_text(encoding="utf-8"))
    spec.setdefault("slug", proj.name)
    out = proj / "out"; out.mkdir(exist_ok=True)
    t_start = time.time()

    text, chars, starts, ends = voiceover(spec, out, draft, preview=stills_only)
    tl = timeline(spec, text, chars, starts, ends)
    (out / "timeline.json").write_text(json.dumps(tl, ensure_ascii=False, indent=1), encoding="utf-8")
    log(f"timeline: {len(tl['beats'])} beats, {tl['duration']:.1f}s")

    node = lambda *a: subprocess.run(["node", str(ENGINE / "render.js"), str(proj), *a], check=True)
    for old in (out / "stills").glob("*.png") if (out / "stills").exists() else []:
        old.unlink()
    mids = [round(b["t0"] + (b["t1"] - b["t0"]) * 0.7, 1) for b in tl["beats"]]
    node("--stills", ",".join(map(str, mids)))
    contact_sheet(out, tl)
    safe = subprocess.run(["node", str(ENGINE / "render.js"), str(proj), "--safe"], capture_output=True, text=True)
    print(safe.stdout.strip())
    write_texts(spec, out)
    if stills_only:
        log("stills done:", os.path.relpath(out / "contact.png"))
        return

    log("rendering video")
    node()
    log("mixing sound")
    mix(spec, tl, out)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(out / "silent.mp4"), "-i", str(out / "mix.wav"),
                    "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
                    "-shortest", "-movflags", "+faststart", str(out / "final.mp4")], check=True)
    cover_t = spec.get("cover_time", round(tl["beats"][0]["t1"] * 0.8, 2))
    node("--stills", str(cover_t), "--cover")
    (out / "stills" / f"t{float(cover_t):.1f}.png").replace(out / "cover.png")
    lufs = loudness(out / "final.mp4")
    build = {"slug": spec["slug"], "duration": tl["duration"], "lufs": round(lufs, 1),
             "voice": "draft (silent)" if draft else spec.get("voice", {}).get("provider", "elevenlabs"), "safe_zone": "ok" if safe.returncode == 0 else "PROBLEMS",
             "built": time.strftime("%Y-%m-%d %H:%M"), "seconds_to_build": round(time.time() - t_start)}
    (out / "build.json").write_text(json.dumps(build, indent=2) + "\n")
    if not draft:
        enqueue(spec, proj, out)
    log(f"done: {os.path.relpath(out / 'final.mp4')}  {tl['duration']:.1f}s  {lufs:.1f} LUFS  in {build['seconds_to_build']}s")


if __name__ == "__main__":
    main()
