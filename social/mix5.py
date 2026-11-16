# Mix voiceover + music + UI sound design for build4 videos, then mux into final mp4.
# usage: python3 mix4.py 13 18 ...
import json, wave, os, sys, subprocess, numpy as np
H = os.path.dirname(os.path.abspath(__file__)); OUT = H + '/out5'; os.makedirs(OUT + '/final', exist_ok=True)
SR = 44100; rs = np.random.RandomState(11)
mf = lambda n: 440 * 2 ** ((n - 69) / 12)
T = lambda d: np.arange(int(d * SR)) / SR
def add(buf, y, at, g=1.0):
    i = int(at * SR)
    if i < 0:
        y = y[-i:]; i = 0
    if i >= len(buf) or len(y) == 0: return
    y = y[:len(buf) - i]; buf[i:i + len(y)] += y * g
def lp(x, a):  # one-pole lowpass with per-sample coefficient array or scalar
    y = np.zeros_like(x); s = 0.0; a = np.broadcast_to(a, x.shape)
    for i in range(len(x)): s += a[i] * (x[i] - s); y[i] = s
    return y
# --- sfx ---
def whoosh(d=.55):
    t = T(d); x = rs.randn(len(t)); a = .015 + .5 * np.sin(np.pi * t / d) ** 2
    return lp(x, a) * np.sin(np.pi * t / d) ** 1.4 * 2.4
def sweep(d=1.0):
    t = T(d); x = rs.randn(len(t)); a = .01 + .6 * (t / d) ** 2
    tone = np.sin(2 * np.pi * np.cumsum(120 + 1500 * (t / d) ** 2) / SR) * .25
    return (lp(x, a) * 2.0 + tone) * (t / d) ** 1.3 * np.clip((d - t) / .05, 0, 1)
def riser(d=1.0): return sweep(d) * .9
def hit(d=.7):
    t = T(d); n = lp(rs.randn(len(t)), .08)
    return np.sin(2 * np.pi * np.cumsum(48 + 70 * np.exp(-t * 16)) / SR) * np.exp(-t * 5.5) * .9 + n * np.exp(-t * 22) * 1.2
def pop(d=.16):
    t = T(d); return np.sin(2 * np.pi * np.cumsum(520 + 700 * np.exp(-t * 26)) / SR) * np.exp(-t * 26) * .6
def tick(d=.03):
    t = T(d); n = np.diff(rs.randn(len(t) + 1)); return n * np.exp(-t * 160) * .5
def tap(d=.14):
    t = T(d); return np.sin(2 * np.pi * 180 * t) * np.exp(-t * 40) * .7 + np.diff(rs.randn(len(t) + 1)) * np.exp(-t * 120) * .25
def chime(d=2.2):
    t = T(d); return sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * dk) for f, a, dk in [(880, 1, 2.2), (1318.5, .6, 2.6), (1760, .35, 3.2), (2637, .2, 4)]) * .45
SFX = {'whoosh': whoosh(), 'sweep': sweep(), 'riser': riser(), 'hit': hit(), 'pop': pop(), 'tick': tick(), 'tap': tap(), 'chime': chime()}
GAIN = {'whoosh': .30, 'sweep': .32, 'riser': .26, 'hit': .50, 'pop': .22, 'tick': .10, 'tap': .30, 'chime': .42}
# --- music ---
ROOT = {13: 50, 14: 52, 15: 47, 16: 53, 17: 45, 18: 50, 19: 55, 20: 48, 21: 52, 22: 49, 23: 54}
MODE = {13: 'lift', 14: 'major', 15: 'major', 16: 'lift', 17: 'minor', 18: 'minor', 19: 'lift', 20: 'major', 21: 'minor', 22: 'lift', 23: 'major'}
BPM = {13: 100, 14: 92, 15: 88, 16: 104, 17: 96, 18: 90, 19: 108, 20: 84, 21: 98, 22: 106, 23: 112}
PROG = {'major': [(0, 'M'), (7, 'M'), (9, 'm'), (5, 'M')], 'minor': [(0, 'm'), (8, 'M'), (3, 'M'), (10, 'M')], 'lift': [(0, 'M'), (5, 'M'), (9, 'm'), (7, 'M')]}
def pad(f, d):
    t = T(d); e = np.minimum(1, t / 1.2) * np.clip((d - t) / 1.0, 0, 1)
    return (np.sin(2*np.pi*f*t) + .6*np.sin(2*np.pi*f*1.004*t) + .5*np.sin(2*np.pi*f*.996*t) + .25*np.sin(4*np.pi*f*t)) * e * .1
def pluck(f, d=.5):
    t = T(d); return (np.sin(2*np.pi*f*t) + .4*np.sin(4*np.pi*f*t) + .15*np.sin(6*np.pi*f*t)) * np.exp(-t*7) * (1-np.exp(-t*400)) * .2
def bassn(f, d=.6):
    t = T(d); return np.sin(2*np.pi*f*t) * np.exp(-t*3.5) * .55
def kick(d=.3):
    t = T(d); return np.sin(2*np.pi*np.cumsum(46 + 90*np.exp(-t*26))/SR) * np.exp(-t*9) * .8
def hat(d=.06):
    t = T(d); return np.diff(rs.randn(len(t) + 1)) * np.exp(-t*80) * .12
def music(n, dur, intro):
    buf = np.zeros(int((dur + 1) * SR)); bpm = BPM[n]; beat = 60 / bpm; root = ROOT[n]; prog = PROG[MODE[n]]
    t = 0.0; ci = 0; L = beat * 4
    while t < dur:
        r, q = prog[ci % 4]; third = 3 if q == 'm' else 4; ch = [root + r, root + r + third, root + r + 7]
        for nn in ch: add(buf, pad(mf(nn + 12), L + .9), t, 1.0)
        add(buf, bassn(mf(ch[0] - 12), L), t, .9)
        arp = ch + [ch[0] + 12, ch[1] + 12, ch[2] + 12]; pat = [0, 2, 4, 3, 5, 4, 2, 1] if n % 2 else [0, 1, 2, 4, 3, 5, 4, 2]
        for s in range(8):
            at = t + s * L / 8
            if at > intro - .3:
                y = pluck(mf(arp[pat[s] % 6] + 24)); add(buf, y, at, .9); add(buf, y, at + beat * .75, .3)
        for b in range(4):
            at = t + b * beat
            if at > intro + .2: add(buf, kick(), at, .5)
            add(buf, hat(), at + beat / 2, 1.0 if at > intro else .4)
        t += L; ci += 1
    buf = buf[:int(dur * SR)]; tt = np.arange(len(buf)) / SR
    buf *= np.minimum(1, tt / .8) * np.clip((dur - tt) / 1.8, 0, 1)
    return buf / (np.abs(buf).max() + 1e-9)
def load(f):
    w = wave.open(f); a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32) / 32768; sr = w.getframerate(); w.close()
    return a if sr == SR else np.interp(np.arange(0, len(a) * SR / sr) / (SR / sr), np.arange(len(a)), a)
sm = lambda x, w: np.convolve(x, np.ones(w) / w, 'same')
def write(f, y):
    y = np.clip(y, -1, 1); st = np.stack([y, y], 1); w = wave.open(f, 'wb'); w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((st * 32767).astype(np.int16).tobytes()); w.close()
for n in map(int, sys.argv[1:]):
    tl = [f for f in os.listdir(OUT) if f.startswith(f'post{n}_') and f.endswith('.timeline.json')]
    if not tl: print('no timeline', n); continue
    d = json.load(open(f'{OUT}/{tl[0]}')); total = d['total']; tag = d['tag']
    vo = np.zeros(int((total + 1) * SR)); sfx = np.zeros_like(vo)
    if d.get('voFile'):
        a = load(f"{H}/{d['voFile']}"); a = a / (np.abs(a).max() + 1e-9) * .93; a = np.tanh(a * 1.25) / np.tanh(1.25); add(vo, a, d.get('voOff', 0.3))
    for e in d['EV']: add(sfx, SFX[e['type']], e['t'], GAIN[e['type']] * e['g'])
    m = music(n, total, 0.3); m = np.pad(m, (0, max(0, len(vo) - len(m))))[:len(vo)]
    env = sm(np.abs(vo), int(.12 * SR)); duck = 1 - .62 * np.clip(env / .05, 0, 1); duck = sm(duck, int(.25 * SR))
    mix = (m * .42 * duck + vo * 1.0 + sfx)[:int(total * SR)]; write(f'{OUT}/{tag}.wav', mix)
    subprocess.run(['ffmpeg', '-y', '-v', 'error', '-i', f'{OUT}/{tag}_silent.mp4', '-i', f'{OUT}/{tag}.wav', '-c:v', 'copy', '-af', 'loudnorm=I=-14:TP=-1.5:LRA=9', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', f'{OUT}/final/{tag}.mp4'], check=True)
    print('final', tag, round(total, 1))
