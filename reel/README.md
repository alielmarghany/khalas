# Khalas (خلاص) — 9s Instagram Reel

1080×1920 · 30 fps · H.264 + AAC 48 kHz · 9.0 s · loops cleanly.

## Re-render (one command)

```bash
bash reel/src/build.sh
```

Requires: Node + Playwright/Chromium, ffmpeg, Python 3 with `numpy scipy pyloudnorm`.
The build generates the audio, renders all 270 frames, muxes them, exports the covers and runs `verify.py`
(ffprobe specs, EBU R128 loudness, verification stills, A/V sync table).
`node reel/src/check_safe.js` scans every frame for text in the Instagram UI zones (top 160 px, bottom 420 px).

## Layout

| path | what |
|---|---|
| `src/timeline.json` | **single source of timing** for picture and sound (seconds → `floor(t*30+0.5)` frame) |
| `src/scene/` | HTML/CSS/JS scene; `window.setFrame(n)` is a pure function of the frame |
| `src/render.js` | Playwright frame-by-frame capture → ffmpeg (`--frames 0,90 --dir X` for stills) |
| `src/audio.py` | procedural soundtrack (numpy/scipy), master to −14 LUFS, writes `out/audio_events.json` |
| `src/assets/` | Cairo (OFL, local woff2) + Khalas logo |
| `out/` | `khalas_reel.mp4`, `khalas_reel_silent.mp4`, `audio.wav`, `cover.png` (3.8 s), `cover_full_card.png` (5.5 s) |

Brand: accent colours come from the landing page (`index.html`): cobalt `#2340FF`, tick-yellow `#FFC933`, muted `#AEB6D9`.
