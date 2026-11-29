# Khalas promo (46 s, 1080×1920, 30 fps)

| file | what |
|---|---|
| `khalas_promo.html` | the animation. **`CONFIG` at the top holds every string, colour and timing.** All motion is a pure function of `t` (`renderAt(t)`), with no CSS animations or timers. |
| `preview.html` | scrubber: play/pause, frame stepping, scene markers, safe-area overlay, plays `audio/mix.wav` in sync. Open it directly in Chrome. |
| `khalas_promo.mp4` | final render: H.264 High (CRF 16, yuv420p, bt709) + AAC 192k main mix (−14 LUFS) + a second AAC track with the voiceover stem alone |
| `audio/` | `mix.wav` (VO + ducked music + SFX), `music.wav`, `sfx.wav`, `vo.wav`; `vo_cache/` holds the generated TTS lines |
| `vo.py` | voiceover: generates `CONFIG.voiceover.lines` with ElevenLabs (cached per line), trims silence, places each line at its `t`, speeds up lines that would overlap |
| `check.js` | samples the timeline at 10 fps and fails if any visible text leaves the safe area (60 px sides, top 200, bottom 340), is clipped by a container, or has Arabic line-height < 1.5 |
| `render.js` | Playwright → PNG frames → ffmpeg (4 parallel segments, concatenated); also exports `build/cues.json` (SFX cue list) |
| `audio.py` | synthesizes the ~100 BPM instrumental + SFX from `cues.json` (numpy only) |
| `build.sh` | full pipeline: fonts → check → render → audio → mux |

Rebuild after editing CONFIG: `./build.sh` (≈4–5 min). Requires node + playwright, ffmpeg, python3 + numpy.

Voiceover: edit `CONFIG.voiceover` (lines, timings, voice) and run `python3 vo.py && python3 audio.py` + the ffmpeg step; no re-render needed. The voice is ElevenLabs "Brian" on eleven_multilingual_v2, a premade voice verified for Arabic, because the free plan can't use library voices via the API. On a paid plan, set `voiceId` to an Egyptian voice (e.g. Haytham `IES4nrmZdUBHByLBde0P`, already in the account) and re-run.

Fonts (Cairo, Tajawal, IBM Plex Mono; SIL OFL) are inlined into `fonts.css` by `build_fonts.js` so pages work from `file://`.
