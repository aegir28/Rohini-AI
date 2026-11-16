# Generate per-post music + SFX, mix with voiceover (ducked), mux into final mp4.
import json, wave, os, sys, subprocess, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); OUT = H + '/out2'; os.makedirs(OUT + '/final', exist_ok=True)
SR = 44100; rs = np.random.RandomState(7)
mf = lambda n: 440 * 2 ** ((n - 69) / 12)
def T(d): return np.arange(int(d * SR)) / SR
def add(buf, y, at, g=1.0):
    i = int(at * SR)
    if i >= len(buf): return
    y = y[:len(buf) - i]; buf[i:i + len(y)] += y * g
def pad(f, d):
    t = T(d); e = np.minimum(1, t / 1.0) * np.clip((d - t) / 0.9, 0, 1)
    return (np.sin(2*np.pi*f*t) + .6*np.sin(2*np.pi*f*1.004*t) + .5*np.sin(2*np.pi*f*.996*t) + .25*np.sin(4*np.pi*f*t)) * e * .12
def pluck(f, d=.55):
    t = T(d); return (np.sin(2*np.pi*f*t) + .45*np.sin(4*np.pi*f*t) + .2*np.sin(6*np.pi*f*t)) * np.exp(-t*6.5) * (1-np.exp(-t*300)) * .22
def bass(f, d=.7):
    t = T(d); return np.sin(2*np.pi*f*t) * np.exp(-t*3.2) * .5
def kick(d=.35):
    t = T(d); f = 45 + 95*np.exp(-t*26); return np.sin(2*np.pi*np.cumsum(f)/SR) * np.exp(-t*8) * .8
def hat(d=.08):
    t = T(d); n = np.diff(rs.randn(len(t)+1)); return n * np.exp(-t*70) * .18
def clap(d=.2):
    t = T(d); n = rs.randn(len(t)); n = n - np.convolve(n, np.ones(8)/8, 'same'); return n * np.exp(-t*22) * .25
def whoosh(d=.6):
    t = T(d); x = rs.randn(len(t)); y = np.zeros(len(t)); a = .02 + .5*np.sin(np.pi*t/d)**2; s = 0
    for i in range(len(t)): s += a[i]*(x[i]-s); y[i] = s
    return y * np.sin(np.pi*t/d)**1.5 * 2.2
def pop(f=1.0, d=.18):
    t = T(d); return np.sin(2*np.pi*np.cumsum((760*np.exp(-t*20)+240)*f)/SR) * np.exp(-t*24) * .7
def impact(d=.7):
    t = T(d); n = rs.randn(len(t)); n = np.convolve(n, np.ones(30)/30, 'same')
    return (np.sin(2*np.pi*np.cumsum(55+80*np.exp(-t*14))/SR) * np.exp(-t*6) * .9 + n * np.exp(-t*18) * 1.5)
def riser(d=1.0):
    t = T(d); x = rs.randn(len(t)); y = np.zeros(len(t)); a = .01 + .45*(t/d)**2; st = 0
    for i in range(len(t)): st += a[i]*(x[i]-st); y[i] = st
    tone = np.sin(2*np.pi*np.cumsum(180+1800*(t/d)**2)/SR) * .3
    return (y*2.0 + tone) * (t/d)**1.6 * np.clip((d-t)/.04, 0, 1)
def ding(d=1.4):
    t = T(d); return (np.sin(2*np.pi*1318.5*t) + .5*np.sin(2*np.pi*1975.5*t) + .25*np.sin(2*np.pi*2637*t)) * np.exp(-t*3.2) * .35
STY = {'major': [(0,'M'),(7,'M'),(9,'m'),(5,'M')], 'minor': [(0,'m'),(8,'M'),(3,'M'),(10,'M')], 'lift': [(0,'M'),(5,'M'),(9,'m'),(7,'M')]}
ROOT = {2: 50, 3: 45, 4: 52, 5: 47, 6: 48, 7: 50, 8: 53, 9: 46, 10: 51, 11: 49, 12: 55}
MODE = {2: 'major', 3: 'minor', 4: 'lift', 5: 'major', 6: 'lift', 7: 'major', 8: 'major', 9: 'minor', 10: 'lift', 11: 'minor', 12: 'major'}
BPM = {'ambient': 72, 'pulse': 100, 'uplift': 112}
def music(n, style, dur):
    buf = np.zeros(int((dur + 1) * SR)); bpm = BPM[style]; beat = 60 / bpm; root = ROOT[n]; prog = STY[MODE[n]]
    ci = 0; t = 0.0
    while t < dur:
        r, q = prog[ci % 4]; third = 3 if q == 'm' else 4; ch = [root + r, root + r + third, root + r + 7]
        L = beat * 4
        for k, nn in enumerate(ch): add(buf, pad(mf(nn + 12), L + .8), t, 1.0)
        add(buf, bass(mf(ch[0] - 12), L), t, 1.0)
        arp = ch + [ch[0] + 12, ch[1] + 12, ch[2] + 12]
        steps = 8 if style != 'ambient' else 4
        pat = [0, 2, 4, 3, 5, 4, 2, 1] if n % 2 else [0, 1, 2, 4, 3, 5, 4, 2]
        for s in range(steps):
            at = t + s * (L / steps)
            if style == 'ambient' and rs.rand() < .3: continue
            add(buf, pluck(mf(arp[pat[s % 8] % 6] + 24)), at, .9)
        if style != 'ambient':
            for b in range(4):
                add(buf, kick(), t + b * beat, .55 if style == 'pulse' else .75)
                if style == 'uplift':
                    add(buf, hat(), t + b * beat + beat / 2, 1.0)
                    if b % 2: add(buf, clap(), t + b * beat, 1.0)
                if style == 'pulse': add(buf, bass(mf(ch[0] - 12), beat), t + b * beat + beat / 2, .6)
        t += L; ci += 1
    buf = buf[:int(dur * SR)]; tt = np.arange(len(buf)) / SR
    buf *= np.minimum(1, tt / .6) * np.clip((dur - tt) / 1.6, 0, 1)
    return buf / (np.abs(buf).max() + 1e-9)
def load(f):
    w = wave.open(f); a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768; sr = w.getframerate(); w.close()
    return np.interp(np.arange(0, len(a) * SR / sr) / (SR / sr), np.arange(len(a)), a)
def smooth(x, w): return np.convolve(x, np.ones(w) / w, 'same')
def write(f, y):
    y = np.clip(y, -1, 1); st = np.stack([y, y], 1); w = wave.open(f, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype(np.int16).tobytes()); w.close()
W, P, IMP = whoosh(.7), [pop(f) for f in (1, 1.25, 1.5, 1.125)], impact()
plan = json.load(open(OUT + '/plan.json'))
only = [a for a in sys.argv[1:]]
for tag, p in plan.items():
    if only and not any(tag.startswith(f'post{int(o):02d}') for o in only): continue
    if p.get('musicOnly'):
        m = music(p['n'], p['music'], p['musicOnly']); write(f'{OUT}/{tag}_music-bed.wav', m * .8)
        subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', f'{OUT}/{tag}_music-bed.wav', '-b:a', '192k', f'{OUT}/final/{tag}_MUSIC-BED_for-your-clip.mp3'], check=True); print('music bed', tag); continue
    tl = f'{OUT}/{tag}.timeline.json'
    if not os.path.exists(tl): print('skip', tag); continue
    d = json.load(open(tl)); total = d['total']; n = len(d['scenes'])
    vo = np.zeros(int((total + 1) * SR)); sfx = np.zeros_like(vo)
    for i, s in enumerate(d['scenes']):
        st = d['starts'][i]
        if s.get('voFile'):
            a = load(s['voFile']); a = a / (np.abs(a).max() + 1e-9) * .92; a = np.tanh(a * 1.3) / np.tanh(1.3); add(vo, a, st + .35)
        if i > 0:
            add(sfx, W, st - .34, .34); add(sfx, IMP, st - .02, .30)
        if i == n - 1 and n > 1: add(sfx, riser(1.0), st - 1.0, .22)
        for k, r in enumerate(d['reveals'][i][:5]):
            add(sfx, P[(i + k) % 4], st + r + .04, .15)
        if i == n - 1:
            for k, f in enumerate([1, 1.122, 1.26, 1.498, 1.682]): add(sfx, pop(f), st + .42 + k * .12, .26)
            add(sfx, ding(), st + 1.05, .5)
    m = music(p['n'], p['music'], total)
    m = np.pad(m, (0, len(vo) - len(m)))[:len(vo)]
    env = smooth(np.abs(vo), int(.12 * SR)); duck = 1 - .68 * np.clip(env / .05, 0, 1); duck = smooth(duck, int(.25 * SR))
    mix = m * .5 * duck + vo * 1.0 + sfx
    mix = mix[:int(total * SR)]; write(f'{OUT}/{tag}.wav', mix)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', f'{OUT}/{tag}_silent.mp4', '-i', f'{OUT}/{tag}.wav', '-c:v', 'copy', '-af', 'loudnorm=I=-15:TP=-1.5:LRA=9', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', f'{OUT}/final/{tag}.mp4'], check=True)
    print('final', tag, round(total, 1))
