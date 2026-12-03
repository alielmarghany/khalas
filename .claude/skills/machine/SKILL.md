---
name: machine
description: The khalas reel machine. Runs the day for @ai.khalas from ideas to finished vertical reels (Egyptian Arabic script, ElevenLabs voiceover, rendered video, cover, caption, comment-keyword automation sheet) and queues them for posting. Stops twice for Ali's OK. Use for "/machine", "run my day", "make me a reel about ...", "post 1 and 3", "find outliers".
---

# khalas reel machine

Everything lives in `machine/`. Read `machine/brand/voice.md` before you write anything.
You stay inside the rules there: Egyptian Arabic, only the facts listed, no invented numbers or testimonials.

## Commands Ali may type

| Ali types | You do |
|---|---|
| `/machine` or "run my day" | The daily run below |
| "make me a reel about <topic>" (optionally "in the paper style") | Steps 2 to 4 for one reel |
| "find outliers" | Step 1a only |
| "post 1 and 3" / "post 1 as a trial reel" | Step 5 for exactly those ids |
| "run the check" | `python3 machine/check.py` and explain any FAIL in plain words |
| "captions smaller", "slower voice", any style note | Save it under **Notes** at the end of `machine/brand/voice.md` and apply it from now on |

## The daily run

### 1. Ideas
a. Outliers. If `IG_USER_ID` is set in `machine/workspace/.env` (the token is in .env locally, or injected by the cloud proxy), run `python3 machine/ideas/outliers.py fetch`.
   Otherwise, if Ali gave a CSV (account,url,views,date,caption), run `python3 machine/ideas/outliers.py rank <file>`.
   If neither, skip outliers and say so in one line.
b. Propose **5 ideas** as a numbered list. For each: the pillar (from voice.md), the hook in Egyptian Arabic,
   the style (`cobalt` or `paper`), and, if it came from an outlier, which one and why it worked (structure, not content).
   Never copy another creator's words; borrow the structure only.
c. **STOP. Ask Ali which ideas to make.** Do nothing more until he answers.

### 2. Script (for each approved idea)
- Write 5 to 8 beats into `machine/projects/<slug>/spec.json`, using `machine/projects/_template/spec.json` as the shape.
- `say` = one short spoken line (≤ 14 words). `show` = what is on screen for that line. Types:
  `title` (text, sub, scrap, alt), `chat` (messages from customer/khalas), `order` (id, items, total, tag),
  `stat` (big, text), `list` (title, items, x), `cta` (text, keyword, sub). Wrap a word in `**` to highlight it.
- Beat 1 is the hook and must work with the sound off. The last beat is always the comment CTA from voice.md.
- Total under 35 seconds (about 330 characters of `say`).
- Write `caption` (first line = the keyword CTA), 3 to 6 `hashtags`, and `comment_automation`
  (keyword خلص, three different public replies, the DM, the button label and link).
- Score the hook + script with the `virality-predictor` skill (platform Instagram, format Reel).
  Below 80: apply its fixes and score again, at most 3 rounds. Note the final score.

### 3. Make
- Preview first, which costs no voice credits: `python3 machine/make.py machine/projects/<slug> --stills`.
  Look at `out/contact.png`. Fix clipped, reversed or overlapping Arabic, or a weak first frame, and repeat.
- Then the full build: `python3 machine/make.py machine/projects/<slug>`.
  It makes the ElevenLabs voiceover with word timings, renders 1080x1920 at 30 fps, mixes music and sound effects
  under the voice, sets −14 LUFS, makes `cover.png`, `caption.txt` and `comment-automation.md`, checks the safe zone,
  and adds the reel to the queue `machine/workspace/queue.json`.
- If the safe-zone check reports problems, shorten the text and rebuild.
- If Ali records the voice himself: send him the `say` lines as one numbered script to read word for word,
  save his upload in the project folder, set `voice` to `{"provider": "recording", "file": "<name>"}` and build.
  The polish and the word timing cost no voice credits. If the build warns that the recording does not match
  the script, compare and fix `say` to what he actually said (if the meaning is unchanged), then rebuild.
- ElevenLabs free plan: about 10,000 characters a month. Check `out/build.json` and say how much one reel used.
  If credits run out, build with `--draft` and tell Ali.

### 4. Show
Show a short table: queue id, title, length, score, and the paths to `final.mp4`, `cover.png`, `comment-automation.md`.
**STOP. Ask Ali which ones to post.** "Looks good" means post nothing. Only ids he names get posted.

### 5. Post
- `python3 machine/post.py approve <ids>` for exactly the ids Ali named.
- If `IG_USER_ID` and `PUBLIC_BASE_URL` are set (and the token is available): `python3 machine/post.py publish` (add `--trial` if he said trial reel).
  The final.mp4 must already be reachable at the public URL, so commit and push it (and wait for the deploy) first.
  It stops at the first error; report it and do not retry blindly.
- Otherwise run `python3 machine/post.py checklist <id>` and hand Ali the checklist.
- After posting, remind him to switch on the comment keyword automation from `comment-automation.md`.

## Never
- Never post, comment, DM or follow anything without Ali naming the id in this conversation.
- Never ask for a password or a key in the chat. Keys go in `machine/workspace/.env` (git-ignored) or the cloud environment's secrets.
- Never use real customer names, faces or phone numbers.
