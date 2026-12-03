# khalas reel machine

Claude makes khalas reels for @ai.khalas: it finds what is working, writes it in khalas's voice,
voices it, edits the video and queues it for posting. You approve the ideas and every post.

```
/machine                          → ideas → (your OK) → scripts → videos → (your OK) → posted
make me a reel about <topic>      → one reel
post 1 and 3                      → posts only those two
run the check                     → tests this computer and renders a test video
```

## What is inside

| Path | Job |
|---|---|
| `../.claude/skills/machine/SKILL.md` | The daily run Claude follows (`/machine`) |
| `brand/voice.md` | How khalas sounds, and the only facts a reel may claim |
| `ideas/outliers.py` | Ranks reels that beat their own account's normal (Instagram API or a CSV) |
| `make.py` | One project → voiceover, timeline, video, sound, cover, caption, keyword sheet, queue |
| `engine/` | The video engine: HTML scene rendered frame by frame with Playwright, Cairo font, logo |
| `post.py` | The queue: list, approve by id, publish to Instagram (Graph API), manual checklists |
| `check.py` | Setup check + 2-second test render → `workspace/check-report.txt` |
| `projects/<slug>/spec.json` | One reel: beats (`say` + `show`), caption, hashtags, comment automation |
| `workspace/` | Yours: `.env` (keys, never committed), `watchlist.txt`, `queue.json`, `post-log.txt`, idea reports |

## Styles

- **cobalt**: dark ink background with cobalt glow, yellow highlights. Default.
- **paper**: warm paper background with torn-paper text scraps (`"scrap": true` on a title).

Both share the same scene types: `title`, `chat` (WhatsApp mockup that fills up across beats), `order`
(the khalas order card), `stat`, `list`, `cta`. Captions are word-timed from the voiceover.

## One reel by hand

```bash
cp -r machine/projects/_template machine/projects/my-reel     # edit spec.json
python3 machine/make.py machine/projects/my-reel --stills     # free preview: out/contact.png
python3 machine/make.py machine/projects/my-reel              # full build: out/final.mp4
python3 machine/post.py list
```

Needs Python 3 with numpy + pillow, Node 18+, Playwright with Chromium, and FFmpeg.

## Your own voice

Record the script yourself and the machine polishes it and times every caption to it:
1. Read the `say` lines in order, word for word (a phone voice memo or a WhatsApp voice note is fine).
2. Put the file in the project folder and set `"voice": {"provider": "recording", "file": "my-voice.m4a"}`.
3. `python3 machine/make.py machine/projects/<slug>`. It removes background noise, evens the tone (EQ, de-ess,
   compression), shortens long pauses to 0.28 s, sets the level, then aligns every word to the script with
   ElevenLabs forced alignment (no voice credits). Options: `"tighten": false` keeps your pauses,
   `"speed_up": 1.08` talks a little faster without changing pitch.

## Keys and connections

| What | Where it goes | Needed for |
|---|---|---|
| ElevenLabs | Cloud: already connected. Local: `ELEVENLABS_API_KEY` in `workspace/.env` | Voiceover. The free plan cannot use the Egyptian library voices through the API; a paid plan can (set `voice.voice_id`, e.g. Mawardy `PmRaqkJ2uk3Y9jrp9UjJ`). |
| Instagram Graph API | `IG_TOKEN`, `IG_USER_ID` | Outlier fetch and auto-posting. Needs @ai.khalas as a Business/Creator account linked to a Facebook Page and a Meta app with `instagram_content_publish`. |
| Public video URL | `PUBLIC_BASE_URL` | Instagram downloads the video from a public link (e.g. the deployed site). |
| ManyChat | set up by hand from `comment-automation.md` | The "comment خلص, get the link" DM. |

Music: a soft procedural bed is generated for every reel, so there is nothing to license.
For energy, put a track you may use in the project folder and set `"music": "music.mp3"`, plus optionally
`"music_level"` (default 0.45, 0.6 = energetic), `"music_duck"` (how much it dips under the voice, default 0.6)
and `"music_start"` (seconds to skip). CC0 tracks: search api.openverse.org with `license=cc0`, and keep a
`MUSIC-CREDIT.txt` next to it.
