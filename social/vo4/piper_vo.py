# TEMPORARY voiceover: Piper, one clip per beat (exact beat timing). usage: python3 piper_vo.py 13 14 ...
import sys, json, wave, os, re, numpy as np, piper
H = os.path.dirname(os.path.abspath(__file__)); S = json.load(open(H + '/scripts4.json'))
v = piper.PiperVoice.load(H + '/../voices/en_US-amy-medium.onnx')
try:
    from piper import SynthesisConfig; cfg = SynthesisConfig(length_scale=0.92, noise_scale=0.6, noise_w_scale=0.7)
except Exception: cfg = None
GAP = 0.45
for n in sys.argv[1:]:
    beats = S[n]; chunks = []; segs = []; t = 0.0
    for b in beats:
        txt = re.sub(r'[^\x00-\x7F]+', '', b).replace('One-one-two', 'one one two').replace('one-zero-eight', 'one zero eight').strip()
        f = f'/tmp/_b.wav'
        with wave.open(f, 'wb') as w:
            (v.synthesize_wav(txt, w, syn_config=cfg) if cfg else v.synthesize_wav(txt, w))
        r = wave.open(f); a = np.frombuffer(r.readframes(r.getnframes()), dtype=np.int16).astype(np.float32) / 32768; sr = r.getframerate(); r.close()
        d = len(a) / sr; segs.append([round(t, 2), round(t + d, 2)]); chunks.append(a); chunks.append(np.zeros(int(GAP * sr), dtype=np.float32)); t += d + GAP
    y = np.concatenate(chunks)
    with wave.open(f'{H}/p{n}.wav', 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((np.clip(y, -1, 1) * 32767).astype(np.int16).tobytes())
    json.dump({'file': f'p{n}.wav', 'dur': len(y) / sr, 'segs': segs, 'temp': True}, open(f'{H}/p{n}.json', 'w'))
    print(n, round(len(y) / sr, 1), segs)
