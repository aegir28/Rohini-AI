# Split an ElevenLabs voiceover (with 0.8s breaks between beats) into beat segments.
# usage: python3 split.py NN nbeats   (expects vo4/pNN.mp3)  -> vo4/pNN.wav + vo4/pNN.json
import sys, json, subprocess, wave, numpy as np, os
H = os.path.dirname(os.path.abspath(__file__)); n = sys.argv[1]; nb = int(sys.argv[2])
subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', f'{H}/p{n}.mp3', '-ar', '44100', '-ac', '1', f'{H}/p{n}.wav'], check=True)
w = wave.open(f'{H}/p{n}.wav'); a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768; sr = w.getframerate()
win = int(.025 * sr); env = np.array([np.sqrt((a[i:i + win] ** 2).mean()) for i in range(0, len(a) - win, win)])
thr = max(0.006, env.max() * 0.04); sil = env < thr; runs = []; s = None
for i, v in enumerate(sil):
    if v and s is None: s = i
    if (not v or i == len(sil) - 1) and s is not None:
        (runs.append((s * .025, i * .025)) if (i - s) * .025 >= .3 else None); s = None
runs = [r for r in runs if r[0] > .3 and r[1] < len(a) / sr - .2]
beats = json.load(open(f'{H}/scripts4.json'))[str(int(n))]; assert len(beats) == nb
# speech span, then expected boundary of each beat from character share
t0, t1 = 0.0, len(a) / sr; tot = sum(len(b) for b in beats); cum = 0; est = []
for b in beats[:-1]: cum += len(b); est.append(t1 * cum / tot)
chosen = []; used = set()
for e in est:
    best = None
    for i, r in enumerate(runs):
        if i in used: continue
        mid = (r[0] + r[1]) / 2; cost = abs(mid - e) - 1.2 * (r[1] - r[0])
        if best is None or cost < best[0]: best = (cost, i)
    used.add(best[1]); chosen.append(runs[best[1]])
chosen.sort()
runs = chosen
segs = []; st = 0.0
for r in runs: segs.append([round(st, 2), round(r[0] + .1, 2)]); st = r[1] - .1
segs.append([round(st, 2), round(len(a) / sr, 2)])
json.dump({'file': f'p{n}.wav', 'dur': len(a) / sr, 'segs': segs}, open(f'{H}/p{n}.json', 'w'))
print(n, round(len(a) / sr, 1), segs)
