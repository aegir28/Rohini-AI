# Synthesize voiceover for every scene in out2/plan.json (Piper, offline voices in ./voices)
import json, wave, os, sys, numpy as np, piper
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(H, 'out2'); os.makedirs(OUT + '/vo', exist_ok=True)
plan = json.load(open(OUT + '/plan.json'))
V = {'en': piper.PiperVoice.load(H + '/voices/en_US-amy-medium.onnx'), 'hi': piper.PiperVoice.load(H + '/voices/hi_IN-priyamvada-medium.onnx')}
try:
    from piper import SynthesisConfig
    cfg = {'en': SynthesisConfig(length_scale=1.02, noise_scale=0.6, noise_w_scale=0.7), 'hi': SynthesisConfig(length_scale=1.05)}
except Exception:
    cfg = {'en': None, 'hi': None}
for tag, p in plan.items():
    for i, s in enumerate(p['scenes']):
        txt = s['tts'].strip()
        if not txt: continue
        f = f'{OUT}/vo/{tag}_{i}.wav'
        with wave.open(f, 'wb') as w:
            if cfg[p['lang']] is not None: V[p['lang']].synthesize_wav(txt, w, syn_config=cfg[p['lang']])
            else: V[p['lang']].synthesize_wav(txt, w)
        r = wave.open(f); s['voFile'] = f; s['voLen'] = r.getnframes() / r.getframerate(); r.close()
    print(tag, [round(s.get('voLen', 0), 1) for s in p['scenes']])
json.dump(plan, open(OUT + '/plan.json', 'w'), indent=1)
