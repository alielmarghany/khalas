#!/usr/bin/env python3
"""Voiceover: generates CONFIG.voiceover.lines with ElevenLabs TTS and places them on the timeline.

- one request per line (with previous/next text so intonation flows), cached in audio/vo_cache/
  by a hash of voice+model+settings+text → re-running only pays for lines you changed
- leading/trailing silence trimmed so `t` is the exact first syllable
- if a line would run into the next one, it is sped up (≤ maxSpeedup, pitch-preserving) and a warning is printed
- writes audio/vo.wav (44.1 kHz stereo, same length as the video)

usage: python3 vo.py            (needs network access to api.elevenlabs.io; key injected by the proxy or $ELEVENLABS_API_KEY)
"""
import hashlib, json, os, subprocess, sys, urllib.error, urllib.request, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, 'audio', 'vo_cache'); os.makedirs(CACHE, exist_ok=True)
CFG = json.loads(subprocess.check_output(['node', os.path.join(HERE, 'read_config.js')]))
VO, DUR, SR = CFG['voiceover'], CFG['video']['duration'], 44100
KEY = os.environ.get('ELEVENLABS_API_KEY', 'proxy-injected')

def tts(text, prev, nxt):
    body = {'text': text, 'model_id': VO['model'], 'language_code': 'ar', 'voice_settings': VO['settings']}
    if prev: body['previous_text'] = prev
    if nxt: body['next_text'] = nxt
    h = hashlib.sha1(json.dumps([VO['voiceId'], body], ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:16]
    mp3 = os.path.join(CACHE, h + '.mp3')
    if not os.path.exists(mp3):
        req = urllib.request.Request(f"https://api.elevenlabs.io/v1/text-to-speech/{VO['voiceId']}?output_format=mp3_44100_128",
                                     data=json.dumps(body).encode(), headers={'xi-api-key': KEY, 'Content-Type': 'application/json'})
        try:
            with urllib.request.urlopen(req, timeout=120) as r: data = r.read()
        except urllib.error.HTTPError as e:
            sys.exit(f'ElevenLabs error {e.code}: {e.read().decode()[:300]}')
        open(mp3, 'wb').write(data); print(f'  generated  {text}')
    else:
        print(f'  cached     {text}')
    return mp3

def decode(mp3, tempo=1.0):
    trim = 'silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.02,areverse,silenceremove=start_periods=1:start_threshold=-42dB:start_silence=0.06,areverse'
    af = trim + (f',atempo={tempo:.4f}' if abs(tempo - 1) > 1e-3 else '')
    raw = subprocess.check_output(['ffmpeg', '-loglevel', 'error', '-i', mp3, '-af', af, '-ac', '2', '-ar', str(SR), '-f', 'f32le', '-'])
    return np.frombuffer(raw, dtype='<f4').reshape(-1, 2).copy()

lines = sorted(VO['lines'], key=lambda l: l['t'])
buf = np.zeros((int(SR * DUR), 2), dtype=np.float32)
print(f"voiceover: {VO['voiceName']} ({VO['voiceId']}), {len(lines)} lines")
for i, l in enumerate(lines):
    mp3 = tts(l['text'], lines[i - 1]['text'] if i else None, lines[i + 1]['text'] if i + 1 < len(lines) else None)
    x = decode(mp3)
    room = (lines[i + 1]['t'] if i + 1 < len(lines) else DUR - 0.25) - l['t'] - 0.08
    d = len(x) / SR
    if d > room:
        tempo = min(VO.get('maxSpeedup', 1.15), d / room)
        x = decode(mp3, tempo); d2 = len(x) / SR
        print(f"    {l['t']:5.2f}s  {d:.2f}s > {room:.2f}s room → sped up ×{tempo:.2f} → {d2:.2f}s" + ('   ⚠ still overlaps' if d2 > room + 0.02 else ''))
    else:
        print(f"    {l['t']:5.2f}s  {d:.2f}s (room {room:.2f}s)")
    a = int(l['t'] * SR); b = min(len(buf), a + len(x)); buf[a:b] += x[:b - a]
fade = int(0.006 * SR)
peak = np.abs(buf).max() + 1e-9; buf *= 0.89 / peak
with wave.open(os.path.join(HERE, 'audio', 'vo.wav'), 'wb') as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(buf, -1, 1) * 32767).astype('<i2').tobytes())
print('→ audio/vo.wav')
