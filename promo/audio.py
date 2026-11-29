#!/usr/bin/env python3
"""Synthesizes the soundtrack for the Khalas promo (no samples, fully deterministic).

  music.wav  – upbeat lo-fi / electronic instrumental, ~100 BPM, no vocals
  sfx.wav    – pops, typing ticks, whooshes, swell, dings… placed from build/cues.json
              (cues.json is exported by render.js straight from the page, so SFX follow CONFIG timings)
  vo.wav     – empty (silent) voiceover track, same length
  mix.wav    – music (low) + sfx, used for the MP4 and preview.html

usage: python3 audio.py [--bpm 100] [--music-db -10]
"""
import json, os, sys, wave
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, 'build'); AUD = os.path.join(HERE, 'audio')
os.makedirs(BUILD, exist_ok=True); os.makedirs(AUD, exist_ok=True)

def arg(k, d):
    return type(d)(sys.argv[sys.argv.index('--' + k) + 1]) if '--' + k in sys.argv else d

SR = 44100
DUR = 46.0
BPM = arg('bpm', 100.0)
MUSIC_DB = arg('music-db', -10.0)      # music level under the SFX
BEAT = 60.0 / BPM
BAR = 4 * BEAT
BAR0 = 29.0 - round((29.0 - 0.2) / BAR) * BAR   # put a downbeat exactly on the S9 drop (29.0 s)
BREAK = (26.6, 29.0)                   # drums out / filter down under "THE TURN"
OUTRO = 44.6
N = int(SR * DUR)
rng = np.random.default_rng(7)
t_all = np.arange(N) / SR

# ---------------------------------------------------------------- helpers
def fft_filter(x, lo=None, hi=None, order=2):
    """zero-phase smooth band filter in the frequency domain"""
    n = len(x); X = np.fft.rfft(x, n * 2); f = np.fft.rfftfreq(n * 2, 1 / SR)
    g = np.ones_like(f)
    if hi: g *= 1 / np.sqrt(1 + (f / hi) ** (2 * order))
    if lo: g *= 1 / np.sqrt(1 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
    return np.fft.irfft(X * g)[:n]

def add(buf, sig, at, gain=1.0, pan=0.0):
    i = int(round(at * SR))
    if i >= len(buf) or i + len(sig) <= 0: return
    s = sig if sig.ndim == 2 else np.stack([sig * np.sqrt(0.5 * (1 - pan)), sig * np.sqrt(0.5 * (1 + pan))], 1)
    a, b = max(i, 0), min(i + len(s), len(buf))
    buf[a:b] += gain * s[a - i:b - i]

def env(n, a=0.005, d=4.0):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(a, 1e-4)) * np.exp(-t * d)

def note(m): return 440.0 * 2 ** ((m - 69) / 12)

def reverb(x, secs=1.2, wet=0.18, seed=3):
    r = np.random.default_rng(seed); n = int(SR * secs)
    ir = r.standard_normal((n, 2)) * np.exp(-np.arange(n) / SR * 5.0)[:, None]
    ir[:, 0] = fft_filter(ir[:, 0], hi=6000); ir[:, 1] = fft_filter(ir[:, 1], hi=6000)
    ir /= np.sqrt((ir ** 2).sum(0))
    out = np.zeros_like(x)
    for c in range(2):
        L = len(x) + n; F = int(2 ** np.ceil(np.log2(L)))
        out[:, c] = np.fft.irfft(np.fft.rfft(x[:, c], F) * np.fft.rfft(ir[:, c], F), F)[:len(x)]
    return x + wet * out

# ---------------------------------------------------------------- MUSIC
# progression (one bar each): Fmaj9 – G6 – Em7 – Am9   (bright, modern)
PROG = [(53, [65, 69, 72, 76, 79]), (55, [67, 71, 74, 76]), (52, [64, 67, 71, 74]), (57, [64, 69, 72, 76, 71])]

def ep_voice(f, dur, vel=1.0):
    n = int(SR * dur); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t + 0.6 * np.sin(2 * np.pi * f * t) * np.exp(-t * 6))  # FM-ish electric piano
    s += 0.25 * np.sin(2 * np.pi * 2 * f * t) * np.exp(-t * 4)
    return vel * s * env(n, 0.004, 2.2) * (1 + 0.08 * np.sin(2 * np.pi * 5 * t))

def pad_voice(f, dur):
    n = int(SR * dur); t = np.arange(n) / SR; s = np.zeros(n)
    for h in range(1, 7):
        s += np.sin(2 * np.pi * f * h * t * (1 + 0.0015 * (h % 2)) ) / h
    a = np.minimum(1, t / 0.35) * np.minimum(1, (dur - t) / 0.3)
    return s * a

def kick():
    n = int(SR * 0.45); t = np.arange(n) / SR
    ph = 2 * np.pi * np.cumsum(45 + 95 * np.exp(-t * 32)) / SR
    return (np.sin(ph) * np.exp(-t * 7.5) + 0.25 * rng.standard_normal(n) * np.exp(-t * 300)) * 0.95

def snare():
    n = int(SR * 0.3); t = np.arange(n) / SR
    nz = fft_filter(rng.standard_normal(n), lo=1500, hi=9000) * np.exp(-t * 16)
    return 0.7 * nz + 0.35 * np.sin(2 * np.pi * 190 * t) * np.exp(-t * 28)

def hat(open_=False):
    n = int(SR * (0.22 if open_ else 0.06)); t = np.arange(n) / SR
    return fft_filter(rng.standard_normal(n), lo=7000) * np.exp(-t * (14 if open_ else 70))

def pluck(f, dur=0.22):
    n = int(SR * dur); t = np.arange(n) / SR
    s = 2 / np.pi * np.arcsin(np.sin(2 * np.pi * f * t))   # triangle
    return s * env(n, 0.002, 16)

def bass_note(f, dur):
    n = int(SR * dur); t = np.arange(n) / SR
    s = np.sin(2 * np.pi * f * t) + 0.3 * np.sin(2 * np.pi * 2 * f * t) + 0.12 * np.sin(2 * np.pi * 3 * f * t)
    return np.tanh(1.4 * s) * np.minimum(1, t / 0.006) * np.exp(-t * 2.4) * np.minimum(1, (dur - t) / 0.02)

def music():
    harm = np.zeros((N, 2)); bass = np.zeros((N, 2)); drums = np.zeros((N, 2)); arp = np.zeros((N, 2))
    kicks = []
    nbars = int(np.ceil((DUR - BAR0) / BAR)) + 1
    K, S_, HC, HO = kick(), snare(), hat(), hat(True)
    for b in range(-1, nbars):
        t0 = BAR0 + b * BAR
        if t0 > DUR: break
        root, chord = PROG[b % 4]
        in_break = BREAK[0] - 0.01 <= t0 < BREAK[1] - 0.01
        # chords: pad + EP stabs (on 1 and the "and" of 2, push into next bar)
        for m in chord[:4]:
            add(harm, pad_voice(note(m - 12), BAR + 0.05), t0, 0.05)
        for off, ln, v in [(0, 1.4, 0.9), (1.5 * BEAT, 0.8, 0.6), (3.5 * BEAT, 0.6, 0.45)]:
            for j, m in enumerate(chord):
                add(harm, ep_voice(note(m), ln, v), t0 + off + j * 0.006, 0.09, pan=(j - 2) * 0.18)
        # bass
        if not in_break:
            for off, ln in [(0, 1.2 * BEAT), (1.5 * BEAT, 0.45 * BEAT), (2.5 * BEAT, 1.2 * BEAT), (3.5 * BEAT, 0.45 * BEAT)]:
                add(bass, bass_note(note(root - 12), ln), t0 + off, 0.32)
        # drums
        drums_on = (t0 >= BAR0 - 0.01) and not in_break and t0 < OUTRO
        if drums_on:
            for k_ in [0, 2, 2.5] if b % 2 else [0, 1.75, 2]:
                add(drums, K, t0 + k_ * BEAT, 0.9); kicks.append(t0 + k_ * BEAT)
            for s_ in [1, 3]:
                add(drums, S_, t0 + s_ * BEAT, 0.42, pan=0.05)
            for e in range(8):
                sw = 0.035 if e % 2 else 0.0
                add(drums, HO if e % 4 == 3 else HC, t0 + e * BEAT / 2 + sw, 0.13 if e % 2 else 0.2, pan=0.25)
        # arp (16ths) in the busy sections
        if (2.0 <= t0 < BREAK[0] - 0.01 and t0 >= 4.0) or (BREAK[1] - 0.01 <= t0 < OUTRO):
            tones = sorted(set(chord))
            for s16 in range(16):
                m = tones[(s16 * 3 + b) % len(tones)] + (12 if s16 % 8 >= 4 else 0)
                add(arp, pluck(note(m)), t0 + s16 * BEAT / 4 + (0.012 if s16 % 2 else 0), 0.05, pan=0.35 * np.sin(s16))
    # sidechain on harmony + bass
    sc = np.ones(N)
    for k_ in kicks:
        i = int(k_ * SR); n = int(0.3 * SR)
        if i < N: seg = 1 - 0.55 * np.exp(-np.arange(min(n, N - i)) / SR * 11); sc[i:i + len(seg)] = np.minimum(sc[i:i + len(seg)], seg)
    harm *= sc[:, None]; bass *= sc[:, None]
    # breakdown: low-pass the harmony, swell back
    lp = np.stack([fft_filter(harm[:, c], hi=650) for c in range(2)], 1)
    k = np.clip((t_all - BREAK[0]) / 0.3, 0, 1) * (1 - np.clip((t_all - (BREAK[1] - 0.05)) / 0.05, 0, 1))
    harm = harm * (1 - k[:, None]) + lp * k[:, None]
    # vinyl crackle (lo-fi texture)
    crack = np.zeros(N); idx = rng.integers(0, N, 900); crack[idx] = rng.standard_normal(900) * 0.5
    crack = fft_filter(crack, lo=1200, hi=7000) + fft_filter(rng.standard_normal(N), lo=3000, hi=8000) * 0.004
    mix = harm + bass + drums * 0.9 + arp + np.stack([crack, crack], 1) * 0.6
    mix = reverb(mix, 1.4, 0.12)
    fade = np.clip((DUR - t_all) / 1.4, 0, 1) * np.clip(t_all / 0.05, 0, 1)
    mix *= fade[:, None]
    return mix / (np.abs(mix).max() + 1e-9)

# ---------------------------------------------------------------- SFX
def s_pop(g=1.0):
    n = int(SR * 0.09); t = np.arange(n) / SR
    f = 520 + 700 * np.exp(-t * 45) * (0.9 + 0.2 * rng.random())
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * env(n, 0.001, 42) * 0.8

def s_tick(g=1.0):
    n = int(SR * 0.025); t = np.arange(n) / SR
    f = 2600 + 900 * rng.random()
    return (0.5 * np.sin(2 * np.pi * f * t) + 0.5 * fft_filter(rng.standard_normal(n), lo=3000)) * env(n, 0.0005, 260) * 0.5

def s_whoosh(g=1.0, dur=0.5):
    n = int(SR * dur); t = np.arange(n) / SR; x = rng.standard_normal(n)
    lo, hi = fft_filter(x, lo=200, hi=900), fft_filter(x, lo=1500, hi=7000)
    p = t / dur; w = np.sin(np.pi * p) ** 2
    s = (lo * (1 - p) + hi * p) * w
    out = np.stack([s * (1 - p * 0.7), s * (0.3 + p * 0.7)], 1)
    return out / (np.abs(out).max() + 1e-9) * 0.45

def s_swell(g=1.0, dur=1.2):
    n = int(SR * dur); t = np.arange(n) / SR; p = t / dur
    nz = fft_filter(rng.standard_normal(n), lo=600, hi=9000) * p ** 2.2
    tone = sum(np.sin(2 * np.pi * np.cumsum(f0 * (1 + 2.0 * p ** 2)) / SR) for f0 in (180, 270, 360)) / 3 * p ** 2
    s = 0.6 * nz / (np.abs(nz).max() + 1e-9) + 0.5 * tone
    return s * np.minimum(1, (dur - t) / 0.01)

def s_hit(g=1.0):
    n = int(SR * 1.6); t = np.arange(n) / SR
    boom = np.sin(2 * np.pi * np.cumsum(40 + 60 * np.exp(-t * 18)) / SR) * np.exp(-t * 2.6)
    nz = fft_filter(rng.standard_normal(n), lo=200, hi=4000) * np.exp(-t * 9) * 0.35
    return (boom + nz) * 0.9

def s_ding(g=1.0):
    n = int(SR * 1.3); t = np.arange(n) / SR; s = np.zeros(n)
    for f0, d0 in ((1568, 0.0), (2093, 0.09)):
        i = int(d0 * SR); tt = t[:n - i]
        part = sum(a * np.sin(2 * np.pi * f0 * r * tt) * np.exp(-tt * dk) for r, a, dk in ((1, 1, 4.5), (2.0, .35, 7), (2.76, .25, 9), (5.4, .12, 14)))
        s[i:] += part * np.minimum(1, tt / 0.002)
    return s * 0.42

def s_stamp(g=1.0):
    n = int(SR * 0.5); t = np.arange(n) / SR
    th = np.sin(2 * np.pi * np.cumsum(55 + 110 * np.exp(-t * 30)) / SR) * np.exp(-t * 11)
    cr = fft_filter(rng.standard_normal(n), lo=900, hi=6000) * np.exp(-t * 35) * 0.6
    return (th + cr) * 0.9

def s_click(g=1.0):
    n = int(SR * 0.04); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 1900 * t) * 0.6 + fft_filter(rng.standard_normal(n), lo=2000) * 0.5) * env(n, 0.0005, 150) * 0.7

def s_scan(g=1.0, dur=0.55):
    n = int(SR * dur); t = np.arange(n) / SR; p = t / dur
    s = np.sin(2 * np.pi * np.cumsum(500 + 1500 * p) / SR) * np.sin(np.pi * p) * 0.25
    return s + fft_filter(rng.standard_normal(n), lo=4000) * np.sin(np.pi * p) * 0.05

def s_burst(g=1.0):
    n = int(SR * 0.9); s = np.zeros(n)
    for k in range(18):
        i = int(rng.random() * 0.45 * SR); f = 2200 + 2600 * rng.random(); m = int(0.12 * SR)
        tt = np.arange(min(m, n - i)) / SR; s[i:i + len(tt)] += np.sin(2 * np.pi * f * tt) * np.exp(-tt * 40) * 0.18
    w = s_whoosh(1, 0.6)[:, 0]; s[:len(w)] += w * 0.8
    return s

def s_slash(g=1.0):
    w = s_whoosh(1, 0.32); n = len(w); t = np.arange(n) / SR
    sh = np.sin(2 * np.pi * np.cumsum(1200 + 2400 * t / t[-1]) / SR) * np.sin(np.pi * t / t[-1]) * 0.18
    return w + np.stack([sh, sh], 1)

GEN = dict(pop=s_pop, tick=s_tick, whoosh=s_whoosh, swell=s_swell, hit=s_hit, ding=s_ding, stamp=s_stamp, click=s_click, scan=s_scan, burst=s_burst, slash=s_slash)
LEVEL = dict(pop=0.55, tick=0.32, whoosh=0.5, swell=0.55, hit=0.8, ding=0.5, stamp=0.75, click=0.55, scan=0.5, burst=0.55, slash=0.7)

def sfx(cues):
    buf = np.zeros((N, 2))
    for c in cues:
        typ = c['type']; g = c.get('gain', 1) * LEVEL.get(typ, 0.5)
        sig = GEN[typ]()
        if typ == 'swell':
            add(buf, sig, c['t'], g); continue  # swell ends exactly on the cut it leads into
        add(buf, sig, c['t'], g, pan=float(rng.uniform(-0.25, 0.25)) if sig.ndim == 1 else 0)
    return reverb(buf, 0.9, 0.12, seed=5)

def write(path, x):
    x = np.clip(x, -1, 1); d = (x * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(d.tobytes())

def read_wav(path):
    with wave.open(path) as w:
        x = np.frombuffer(w.readframes(w.getnframes()), dtype='<i2').astype(np.float64) / 32767
        x = x.reshape(-1, w.getnchannels())
    out = np.zeros((N, 2)); n = min(N, len(x)); out[:n] = x[:n] if x.shape[1] == 2 else np.repeat(x[:n], 2, 1)
    return out

def duck_env(vo, depth_db, attack=0.04, release=0.35):
    """sidechain gain curve: drops by depth_db while the voice is speaking"""
    hop = 441; e = np.sqrt(np.mean(vo[:len(vo) // hop * hop].mean(1).reshape(-1, hop) ** 2, 1))
    on = (e > 0.02).astype(float); g = np.zeros_like(on); a, r = hop / SR / attack, hop / SR / release
    for k in range(len(on)):
        prev = g[k - 1] if k else 0.0
        g[k] = prev + (on[k] - prev) * (a if on[k] > prev else r)
    # look-ahead so the music is already down when the first syllable hits
    g = np.maximum(g, np.concatenate([g[6:], np.zeros(6)]))
    g = np.interp(np.arange(N) / hop, np.arange(len(g)), g)
    return 10 ** (depth_db * np.clip(g, 0, 1) / 20)

if __name__ == '__main__':
    cues = json.load(open(os.path.join(BUILD, 'cues.json')))
    cfg = json.loads(__import__('subprocess').check_output(['node', os.path.join(HERE, 'read_config.js')]))
    m = music(); s = sfx(cues)
    s_peak = np.abs(s).max() + 1e-9; s = s / s_peak
    vo_path = os.path.join(AUD, 'vo.wav')
    vo = read_wav(vo_path) if os.path.exists(vo_path) else np.zeros((N, 2))
    has_vo = np.abs(vo).max() > 1e-3
    if has_vo:
        vo = vo / (np.abs(vo).max() + 1e-9)
        m = m * duck_env(vo, cfg['voiceover'].get('duckMusicDb', -9))[:, None]
        s = s * duck_env(vo, -3)[:, None]
    mix = m * 10 ** (MUSIC_DB / 20) + s * (0.5 if has_vo else 0.7) + vo * 0.95
    mix = np.tanh(mix * 1.1) / np.tanh(1.1)          # gentle glue / soft clip
    mix *= 0.89 / (np.abs(mix).max() + 1e-9)          # ≈ -1 dBFS peak
    write(os.path.join(AUD, 'music.wav'), m * 0.7)
    write(os.path.join(AUD, 'sfx.wav'), s * 0.89)
    if not os.path.exists(vo_path): write(vo_path, np.zeros((N, 2)))
    write(os.path.join(AUD, 'mix.wav'), mix)
    print(f'audio: {len(cues)} cues, bpm {BPM}, voiceover {"ON (ducked)" if has_vo else "off"} → audio/mix.wav, music.wav, sfx.wav')
