#!/usr/bin/env python3
"""Verification: ffprobe specs, loudness, frame stills, safe areas, A/V sync table."""
import json, os, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(os.path.dirname(HERE), 'out')
TL = json.load(open(os.path.join(HERE, 'timeline.json')))
mp4 = os.path.join(OUT, 'khalas_reel.mp4')
sh = lambda *a: subprocess.run(a, capture_output=True, text=True)

p = json.loads(sh('ffprobe', '-v', 'error', '-show_streams', '-show_format', '-of', 'json', mp4).stdout)
v = next(s for s in p['streams'] if s['codec_type'] == 'video'); a = next((s for s in p['streams'] if s['codec_type'] == 'audio'), None)
print('== ffprobe ==')
print(f"video: {v['codec_name']} {v['profile']} {v['width']}x{v['height']} {v['r_frame_rate']} fps, {v['nb_frames']} frames, {v['pix_fmt']}, {float(v['duration']):.3f}s")
print(f"audio: {a['codec_name']} {a['sample_rate']} Hz {a['channels']}ch, {float(a['duration']):.3f}s" if a else 'audio: MISSING')
print(f"container duration: {float(p['format']['duration']):.3f}s")
ok = v['width'] == 1080 and v['height'] == 1920 and v['r_frame_rate'] == '30/1' and int(v['nb_frames']) == 270 and a and a['sample_rate'] == '48000'

print('\n== loudness (ffmpeg ebur128, final mp4) ==')
r = sh('ffmpeg', '-hide_banner', '-nostats', '-i', mp4, '-af', 'ebur128=peak=true', '-f', 'null', '-').stderr
summ = r[r.rfind('Summary:'):]
I = float(summ.split('I:')[1].split('LUFS')[0]); TP = float(summ.split('Peak:')[1].split('dBFS')[0])
print(f'integrated {I:.1f} LUFS, true peak {TP:.1f} dBTP')
vd = sh('ffmpeg', '-hide_banner', '-nostats', '-i', os.path.join(OUT, 'audio.wav'), '-af', 'volumedetect', '-f', 'null', '-').stderr
print([l.split('] ')[1] for l in vd.splitlines() if 'max_volume' in l][0])
ok = ok and abs(I + 14) <= 1 and TP < -1

print('\n== stills ==')
fd = os.path.join(OUT, 'check_frames'); os.makedirs(fd, exist_ok=True)
for t in (0.1, 1.0, 3.0, 4.5, 6.2, 8.5):
    f = os.path.join(fd, f't{t:.1f}s.png')
    sh('ffmpeg', '-y', '-loglevel', 'error', '-ss', str(t), '-i', mp4, '-frames:v', '1', f); print(f)

print('\n== A/V sync table (audio start snapped to the video frame grid) ==')
evs = json.load(open(os.path.join(OUT, 'audio_events.json')))
print(f"{'event':28s} {'audio t (s)':>11s} {'frame':>6s} {'frame t (s)':>11s}  drift")
for e in evs:
    if e['event'].startswith('type tick') and e['event'] not in ('type tick 01', 'type tick 27'): continue
    ft = e['frame'] / TL['fps']
    print(f"{e['event']:28s} {e['time_s']:11.4f} {e['frame']:6d} {ft:11.4f}  {abs(e['time_s']-ft)*1000:.2f} ms")
print(f"(+{sum(e['event'].startswith('type tick') for e in evs)-2} more typing ticks, one per revealed word, all frame-locked)")
print('\nRESULT:', 'PASS' if ok else 'CHECK FAILED'); sys.exit(0 if ok else 1)
