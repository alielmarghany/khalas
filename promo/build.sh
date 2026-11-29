#!/usr/bin/env bash
# Full pipeline: fonts → safe-area check → frames → voiceover → audio → khalas_promo.mp4
set -euo pipefail; cd "$(dirname "$0")"
node build_fonts.js
node check.js
node render.js --workers "${WORKERS:-4}"
python3 vo.py      # ElevenLabs voiceover (cached in audio/vo_cache — only changed lines cost characters)
python3 audio.py
ffmpeg -y -loglevel error -i build/video.mp4 -i audio/mix.wav -i audio/vo.wav \
  -map 0:v -map 1:a -map 2:a \
  -c:v copy \
  -filter:a:0 "loudnorm=I=-14:TP=-1.5:LRA=11,alimiter=limit=0.75:level=false" -c:a aac -b:a 192k -ar 48000 \
  -metadata:s:a:0 title="Main mix" -metadata:s:a:1 title="Voiceover stem" \
  -disposition:a:0 default -disposition:a:1 0 \
  -movflags +faststart khalas_promo.mp4
echo "→ khalas_promo.mp4"
