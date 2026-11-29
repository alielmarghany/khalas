#!/usr/bin/env bash
# One command to rebuild everything:  bash reel/src/build.sh
set -euo pipefail
cd "$(dirname "$0")"
OUT=../out; mkdir -p "$OUT"
python3 audio.py                                   # -> out/audio.wav (+ audio_events.json)
node render.js                                     # -> out/khalas_reel_silent.mp4
ffmpeg -y -loglevel error -i "$OUT/khalas_reel_silent.mp4" -i "$OUT/audio.wav" \
  -map 0:v -map 1:a -c:v copy -c:a aac -b:a 192k -ar 48000 -t 9.0 -movflags +faststart "$OUT/khalas_reel.mp4"
node render.js --frames 114 --dir "$OUT/.cover" && mv "$OUT/.cover/f114.png" "$OUT/cover.png" && rmdir "$OUT/.cover"   # 3.8 s
node render.js --frames 165 --dir "$OUT/.cover" && mv "$OUT/.cover/f165.png" "$OUT/cover_full_card.png" && rmdir "$OUT/.cover"   # 5.5 s alt cover
python3 verify.py
