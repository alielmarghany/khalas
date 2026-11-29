#!/usr/bin/env python3
"""Procedural soundtrack for the Khalas reel. numpy + scipy only, no samples.
All event times are read from timeline.json and snapped to the video frame grid
(frame = floor(t*fps + 0.5), start = frame/fps), exactly like scene.js does."""
import json, math, os, sys
import numpy as np
from scipy import signal
from scipy.io import wavfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(os.path.dirname(HERE), 'out')
TL = json.load(open(os.path.join(HERE, 'timeline.json')))
SR, FPS, DUR = TL['sampleRate'], TL['fps'], TL['duration']
N = int(round(SR * DUR))
rng = np.random.default_rng(7)

def frame(t): return int(math.floor(t * FPS + 0.5))
def snap(t): return frame(t) / FPS
def idx(t): return int(round(t * SR))
def db(x): return 10 ** (x / 20)
def midi(m): return 440.0 * 2 ** ((m - 69) / 12)

events = []  # (name, seconds, frame) for the sync table
def ev(name, t):
    s = snap(t); events.append((name, s, frame(t))); return s

mix = np.zeros((N, 2))
bed = np.zeros((N, 2))      # music bed (gets sidechain ducking)

def add(buf, sig, t0, pan=0.0, gain=1.0):
    """Mix a mono or stereo signal into buf at time t0 (s) with equal-power pan."""
    i0 = idx(t0)
    if sig.ndim == 1:
        a = (pan + 1) * math.pi / 4
        sig = np.stack([sig * math.cos(a), sig * math.sin(a)], 1)
    n = min(len(sig), N - i0)
    if n > 0: buf[i0:i0 + n] += sig[:n] * gain

def tvec(d): return np.arange(int(d * SR)) / SR

def svf_bandpass(x, fc, q=2.0):
    """Chamberlin state-variable band-pass with per-sample cutoff (time-varying sweep)."""
    lp = bp = 0.0; y = np.empty_like(x); damp = 1.0 / q
    f = 2 * np.sin(np.pi * np.clip(fc, 20, SR / 6) / SR)
    for i in range(len(x)):
        hp = x[i] - lp - damp * bp
        bp += f[i] * hp; lp += f[i] * bp
        y[i] = bp
    return y

# ---------------------------------------------------------------- music bed
def pad_tone(freqs, d, detune_cents=5, harmonics=7):
    t = tvec(d); L = np.zeros_like(t); R = np.zeros_like(t)
    for f in freqs:
        for k in range(1, harmonics + 1):
            amp = 1.0 / k ** 1.6
            for ch, c in ((L, -detune_cents), (R, detune_cents)):
                ff = f * k * 2 ** (c / 1200)
                ch += amp * np.sin(2 * np.pi * ff * t + rng.uniform(0, 2 * np.pi))
    trem = 1 + 0.08 * np.sin(2 * np.pi * 0.35 * t)
    st = np.stack([L, R], 1) * trem[:, None]
    sos = signal.butter(4, 2500, 'low', fs=SR, output='sos')
    st = signal.sosfilt(sos, st, axis=0)
    return st / (np.sqrt(np.mean(st ** 2)) + 1e-12)   # unit RMS

def env_ad(n, a, r):
    e = np.ones(n); na, nr = int(a * SR), int(r * SR)
    if na: e[:na] = np.linspace(0, 1, na) ** 2
    if nr: e[-nr:] *= np.linspace(1, 0, nr) ** 2
    return e

PAD_RMS = db(-32)
t_card, t_dim = snap(TL['cardIn']), snap(TL['dim'])
# night: A minor (A2 E3 A3 C4 E4), 0 -> card
minor = pad_tone([midi(m) for m in (45, 52, 57, 60, 64)], t_card + 0.25)
minor *= env_ad(len(minor), 0.25, 0.3)[:, None] * PAD_RMS
add(bed, minor, 0.0)
# resolution: C major add9 (C3 G3 C4 D4 E4 G4), card -> dim
major = pad_tone([midi(m) for m in (48, 55, 60, 62, 64, 67)], t_dim - t_card + 0.35)
major *= env_ad(len(major), 0.12, 0.35)[:, None] * PAD_RMS * 1.15
add(bed, major, t_card - 0.05)
# outro: warm Fmaj9/C, fades to silence by 8.95 s for a clean loop
outro_len = 8.95 - t_dim
warm = pad_tone([midi(m) for m in (48, 53, 57, 60, 64, 67)], outro_len, detune_cents=7)
e = np.minimum(1, tvec(outro_len) / 0.35) * np.clip(1 - tvec(outro_len) / outro_len, 0, 1) ** 1.6
warm *= e[:, None] * PAD_RMS * 3.4
add(bed, warm, t_dim)

# plucked arpeggio 70 BPM 16ths over C major, from card -> dim
def pluck(f, d=0.6, tau=0.17):
    t = tvec(d)
    tri = signal.sawtooth(2 * np.pi * f * t, 0.5)
    s = (np.sin(2 * np.pi * f * t) + 0.35 * tri) * np.exp(-t / tau)
    s[:48] *= np.linspace(0, 1, 48)
    return s
step = 60 / TL['pad']['bpm'] / 4
pattern = [72, 76, 79, 84, 79, 76, 74, 79]
k = 0; t = t_card
while t < t_dim - 0.05:
    m = pattern[k % len(pattern)]
    vel = 0.9 if k % 4 == 0 else 0.6
    add(bed, pluck(midi(m)), t, pan=0.35 * math.sin(k * 1.3), gain=db(-22) * vel)
    k += 1; t += step

# ---------------------------------------------------------------- SFX
# notification pop: 880 Hz then 660 Hz, 80 ms each
t0 = ev('notification pop', TL['notif'])
for j, f in enumerate((880, 660)):
    t = tvec(0.08)
    s = (np.sin(2 * np.pi * f * t) + 0.15 * np.sin(4 * np.pi * f * t)) * np.exp(-t / 0.03)
    s[:96] *= np.linspace(0, 1, 96)
    add(mix, s, t0 + j * 0.08, gain=db(-9))

# typing ticks, one per revealed word
hp = signal.butter(2, [2500, 7000], 'band', fs=SR, output='sos')
for i, w in enumerate(TL['words']):
    t0 = ev(f'type tick {i+1:02d}', TL['typeStart'] + i * TL['wordStep'])
    d = rng.uniform(0.020, 0.035)
    s = signal.sosfilt(hp, rng.standard_normal(int(d * SR))) * np.exp(-tvec(d) / (d / 4))
    s /= np.max(np.abs(s)) + 1e-9
    add(mix, s, t0, pan=rng.uniform(-0.4, 0.4), gain=db(-37))

# riser: band-passed noise + sine sweep 200 -> 1200 Hz, ends exactly on the whoosh frame
r0, r1 = ev('riser start', TL['scanStart']), snap(TL['scanEnd'])
d = r1 - r0; t = tvec(d); u = t / d
fc = 400 * (5000 / 400) ** u
nz = svf_bandpass(rng.standard_normal(len(t)), fc, q=3)
fs = 200 * (1200 / 200) ** u
ph = 2 * np.pi * np.cumsum(fs) / SR
riser = (nz / (np.max(np.abs(nz)) + 1e-9) * 0.7 + 0.5 * np.sin(ph)) * u ** 2.2
riser[-120:] *= np.linspace(1, 0, 120)
add(mix, np.stack([riser, np.roll(riser, 240)], 1), r0, gain=db(-14))

# whoosh: 300 ms band-passed noise sweep, panned L -> R
t0 = ev('whoosh', TL['whoosh'])
t = tvec(0.30); u = t / 0.30
fc = 2800 * (350 / 2800) ** u
w = svf_bandpass(rng.standard_normal(len(t)), fc, q=1.6)
w /= np.max(np.abs(w)) + 1e-9
w *= np.sin(np.pi * np.clip(u / 0.35, 0, 1) / 2) * (1 - u) ** 1.5
pan = -0.8 + 1.6 * u
st = np.stack([w * np.cos((pan + 1) * np.pi / 4), w * np.sin((pan + 1) * np.pi / 4)], 1)
add(mix, st, t0, gain=db(-7))

# card arrival soft swell (part of the major lift)
# five UI ticks, a semitone apart, exactly on the field frames + sidechain duck on the bed
duck = np.ones(N)
for i, ft in enumerate(TL['fields']):
    t0 = ev(f'field tick {i+1}', ft)
    f = midi(84 + i)   # C6, C#6, D6, D#6, E6
    t = tvec(0.16)
    s = (np.sin(2 * np.pi * f * t) * np.exp(-t / 0.035) + 0.4 * np.sin(np.pi * f * t) * np.exp(-t / 0.05))
    click = signal.sosfilt(hp, rng.standard_normal(len(t))) * np.exp(-t / 0.002) * 0.3
    s = s + click; s[:24] *= np.linspace(0, 1, 24)
    add(mix, s, t0, pan=-0.2 + 0.1 * i, gain=db(-12))
    i0 = idx(t0); dl = int(0.18 * SR)
    seg = 1 - 0.5 * np.exp(-np.arange(dl) / (0.06 * SR))
    duck[i0:i0 + dl] = np.minimum(duck[i0:i0 + dl], seg[:max(0, min(dl, N - i0))])

# stamp: sub thud + FM bell chime + small reverb
t0 = ev('stamp thud + chime', TL['stamp'])
t = tvec(0.5)
f = 60 + 35 * np.exp(-t / 0.03)
thud = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t / 0.08)
thud[:48] *= np.linspace(0, 1, 48)
t = tvec(1.4)
chime = np.zeros_like(t)
for m in (72, 76, 79, 84):  # C major triad + octave
    fc_ = midi(m); idxm = 2.2 * np.exp(-t / 0.18) + 0.3
    chime += np.sin(2 * np.pi * fc_ * t + idxm * np.sin(2 * np.pi * fc_ * 1.4 * t)) * np.exp(-t / 0.27)
chime[:48] *= np.linspace(0, 1, 48)
chime /= np.max(np.abs(chime))
hit = np.zeros(len(t)); hit[:len(thud)] += thud * 1.0; hit += chime * db(-7)
# tiny reverb: decorrelated exponential noise IRs
irn = int(1.1 * SR); irt = np.arange(irn) / SR
irL = rng.standard_normal(irn) * np.exp(-irt / 0.22); irR = rng.standard_normal(irn) * np.exp(-irt / 0.22)
lp = signal.butter(2, 5000, 'low', fs=SR, output='sos')
irL, irR = signal.sosfilt(lp, irL), signal.sosfilt(lp, irR)
wetL = signal.fftconvolve(chime, irL)[:len(t) + irn]; wetR = signal.fftconvolve(chime, irR)[:len(t) + irn]
wet = np.stack([wetL, wetR], 1); wet /= np.max(np.abs(wet)); wet *= db(-16)
add(mix, hit, t0, gain=db(-5))
add(mix, wet, t0 + 0.012)

# end lines: soft glints under the end-card text (subtle)
for name, key, m in (('end line 2 glint', 'end2', 88), ('logo glint', 'logo', 91)):
    t0 = ev(name, TL[key]); t = tvec(0.8)
    s = np.sin(2 * np.pi * midi(m) * t + 1.2 * np.exp(-t / 0.1) * np.sin(2 * np.pi * midi(m) * 2 * t)) * np.exp(-t / 0.22)
    s[:48] *= np.linspace(0, 1, 48)
    add(mix, s, t0, pan=0.2, gain=db(-26))

for name, key in (('card in (major lift)', 'cardIn'), ('dim / outro chord', 'dim'), ('"خلاص." text', 'end1')):
    ev(name, TL[key])

# ---------------------------------------------------------------- master
out = mix + bed * duck[:, None]
# loop hygiene: 20 ms fade-in, guaranteed silence in the last 30 ms
out[:960] *= np.linspace(0, 1, 960)[:, None]
out[-1440:] = 0
out[-2880:-1440] *= np.linspace(1, 0, 1440)[:, None]

def true_peak(x):
    return np.max(np.abs(signal.resample_poly(x, 4, 1, axis=0)))

def limiter(x, ceiling_db=-1.5, release=0.06, look=0.003):
    c = db(ceiling_db)
    up = signal.resample_poly(x, 4, 1, axis=0)
    pk = np.max(np.abs(up), 1).reshape(-1, 4).max(1)[:len(x)]
    pk = np.pad(pk, (0, len(x) - len(pk)), mode='edge')
    g = np.minimum(1, c / np.maximum(pk, 1e-9))
    la = int(look * SR)
    g = np.lib.stride_tricks.sliding_window_view(np.pad(g, (0, la), constant_values=1), la + 1).min(1)
    # smooth: instant attack (already looked ahead), exponential release
    a = math.exp(-1 / (release * SR)); sm = np.empty_like(g); s = 1.0
    for i, v in enumerate(g):
        s = v if v < s else a * s + (1 - a) * v
        sm[i] = s
    return x * sm[:, None]

import pyloudnorm as pyln
meter = pyln.Meter(SR)
target = -14.0
for it in range(6):
    lufs = meter.integrated_loudness(out)
    out *= db(target - lufs)
    out = np.tanh(out * 1.05) / 1.05 if np.max(np.abs(out)) > 0.9 else out   # soft clip only the hottest moments
    out = limiter(out)
lufs = meter.integrated_loudness(out); tp = 20 * math.log10(true_peak(out))
print(f'master: {lufs:.2f} LUFS integrated, true peak {tp:.2f} dBTP (4x oversampled)')

os.makedirs(OUT, exist_ok=True)
wavfile.write(os.path.join(OUT, 'audio.wav'), SR, (np.clip(out, -1, 1) * 32767).astype(np.int16))
events.sort(key=lambda e: e[1])
json.dump([{'event': n, 'time_s': round(s, 4), 'frame': f} for n, s, f in events],
          open(os.path.join(OUT, 'audio_events.json'), 'w'), ensure_ascii=False, indent=1)
print('wrote', os.path.join(OUT, 'audio.wav'))
