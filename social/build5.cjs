// Rohini AI v5: hook-first, per-video style kits, tight layout, "Try it" CTA (no "coming soon").
const fs = require('fs'), path = require('path');
const B4 = require('./build4.cjs');
const { S, FR, icon, ico, IC } = B4;
const OUT = path.join(__dirname, 'out5'); fs.mkdirSync(OUT, { recursive: true });
const BRAND = '/home/user/sevoai/design/brand';
const LOGO = 'data:image/svg+xml;base64,' + fs.readFileSync(`${BRAND}/rohini-logo-dark.svg`).toString('base64');
const FPS = 30, VO0 = 0.3, TAIL = 0.8, HANDLE = '@ai.rohinicorp', SC = 1.2;
const r2 = x => Math.round(x * 100) / 100, K = o => `data-k='${JSON.stringify(o)}'`;

// ---------- fonts (embedded as data URIs from @fontsource) ----------
const PKG = path.join(__dirname, 'fontpkg/node_modules/@fontsource');
const FSLUG = { 'Instrument Sans': 'instrument-sans', 'Newsreader': 'newsreader', 'Space Grotesk': 'space-grotesk', 'Fraunces': 'fraunces', 'Outfit': 'outfit', 'Anton': 'anton', 'Sora': 'sora', 'Syne': 'syne', 'Unbounded': 'unbounded', 'Bricolage Grotesque': 'bricolage-grotesque', 'Manrope': 'manrope', 'DM Serif Display': 'dm-serif-display', 'JetBrains Mono': 'jetbrains-mono', 'Poppins': 'poppins' };
const cache = {};
function face(fam, w, style = 'normal', subset = 'latin', range = '') {
  const slug = subset === 'devanagari' ? 'noto-sans-devanagari' : FSLUG[fam]; const f = path.join(PKG, slug, 'files', `${slug}-${subset}-${w}-${style}.woff2`);
  if (!fs.existsSync(f)) return '';
  const k = f; if (!cache[k]) cache[k] = fs.readFileSync(f).toString('base64');
  return `@font-face{font-family:'${fam}';font-weight:${w};font-style:${style};src:url(data:font/woff2;base64,${cache[k]}) format('woff2');${range}}`;
}
function fontCss(kit) {
  let css = [400, 500, 600, 700].map(w => face('Instrument Sans', w)).join('') + face('Newsreader', 400) + face('Newsreader', 400, 'italic');
  css += [400, 700, 800].map(w => face('Noto Sans Devanagari', w, 'normal', 'devanagari', 'unicode-range:U+0900-097F,U+200C-200D,U+25CC;')).join('');
  const seen = new Set();
  [kit.top, kit.key, ...(kit.extraFonts || [])].forEach(f => { const id = `${f.fam}|${f.w}|${f.it || ''}`; if (seen.has(id)) return; seen.add(id); css += face(f.fam, f.w, f.it ? 'italic' : 'normal'); if (f.alt) css += face(f.fam, f.alt); });
  return css;
}

// ---------- animated backgrounds ----------
const rng = seed => { let s = seed * 9301 + 49297; return () => (s = (s * 9301 + 49297) % 233280) / 233280; };
function bgLayers(kit, n) {
  const r = rng(n * 13 + 5), a = kit.a, t = kit.t, type = kit.bg.type; let g = '';
  if (type === 'waves') {
    const wav = (y, am, c, d, ph) => { let p = `M0 ${y}`; for (let x = 0; x <= 2160; x += 24) p += `L${x} ${(y + Math.sin(x / 1080 * Math.PI * 2 + ph) * am + Math.sin(x / 270 + ph) * am * .25).toFixed(1)}`; return `<svg class=wave style="top:${y - 60}px;animation:wav ${d}s linear infinite" viewBox="0 ${y - 60} 2160 900" preserveAspectRatio="none"><path d="${p}L2160 1400L0 1400Z" fill="${c}"/></svg>`; };
    g = wav(1080, 80, 'rgba(255,255,255,.05)', 46, n) + wav(1330, 90, 'rgba(0,0,0,.18)', 38, n + 2) + wav(1580, 70, 'rgba(0,0,0,.3)', 30, n + 4);
  } else if (type === 'grid') {
    g = `<svg class=fx viewBox="0 0 1080 1920"><g style="animation:gridm 2.6s linear infinite">${Array.from({ length: 26 }, (_, y) => Array.from({ length: 12 }, (_, x) => `<circle cx=${x * 96 + 24} cy=${y * 96 - 96} r=${(x + y) % 6 === 0 ? 5 : 3} fill="${(x + y) % 6 === 0 ? a : t}" fill-opacity=${(x + y) % 6 === 0 ? .6 : .22} />`).join('')).join('')}</g></svg>`;
  } else if (type === 'rings') {
    g = `<svg class=fx viewBox="0 0 1080 1920">${Array.from({ length: 8 }, (_, i) => `<circle cx=540 cy=900 r=460 fill=none stroke="${i % 2 ? a : t}" stroke-width=3 style="transform-box:fill-box;transform-origin:center;animation:ringx 8s linear infinite;animation-delay:-${i}s"/>`).join('')}</svg>`;
  } else if (type === 'hex') {
    g = `<svg class=fx viewBox="0 0 1080 1920">${Array.from({ length: 18 }, () => { const x = r() * 1080, y = r() * 1920, sz = 40 + r() * 100, c = r() > .5 ? a : t; const p = Array.from({ length: 6 }, (_, k) => `${(x + sz * Math.cos(k * Math.PI / 3)).toFixed(1)},${(y + sz * Math.sin(k * Math.PI / 3)).toFixed(1)}`).join(' '); return `<polygon points="${p}" fill=none stroke="${c}" stroke-opacity=.32 stroke-width=3 style="transform-box:fill-box;transform-origin:center;animation:hexf ${6 + r() * 6}s ease-in-out infinite;animation-delay:-${(r() * 6).toFixed(1)}s"/>`; }).join('')}</svg>`;
  } else if (type === 'net') {
    const pts = Array.from({ length: 34 }, () => [r() * 1300 - 110, r() * 2100 - 90]); let l = '';
    pts.forEach((p, i) => pts.forEach((q, j) => { if (j > i && Math.hypot(p[0] - q[0], p[1] - q[1]) < 340) l += `<line x1=${p[0]} y1=${p[1]} x2=${q[0]} y2=${q[1]} stroke="#F4F7F6" stroke-opacity=.1 stroke-width=2 />`; }));
    g = `<svg class=fx viewBox="0 0 1080 1920"><g style="transform-origin:540px 960px;animation:orb360 100s linear infinite">${l}${pts.map((p, i) => `<circle cx=${p[0]} cy=${p[1]} r=${i % 5 === 0 ? 9 : 4} fill="${i % 5 === 0 ? a : t}" style="transform-box:fill-box;transform-origin:center;animation:pulsx ${2 + r() * 3}s ease-in-out infinite;animation-delay:-${(r() * 4).toFixed(2)}s"/>`).join('')}</g></svg>`;
  } else if (type === 'lines') {
    g = Array.from({ length: 16 }, () => `<div class=spd style="left:${r() * 1200 - 100}px;top:${r() * 1900}px;width:${200 + r() * 500}px;opacity:${.15 + r() * .35};background:linear-gradient(90deg,transparent,${r() > .5 ? a : t},transparent);animation:spd ${1.4 + r() * 2}s linear infinite;animation-delay:-${(r() * 3).toFixed(1)}s"></div>`).join('') + `<div class=alarm></div>`;
  } else if (type === 'orbs') {
    g = Array.from({ length: 6 }, (_, i) => { const sz = 500 + r() * 500, c = [a, t, kit.bg.c[0]][i % 3]; return `<div class=orb style="left:${r() * 900 - 200}px;top:${r() * 1700 - 200}px;width:${sz}px;height:${sz}px;background:radial-gradient(circle,${c}55,transparent 70%);animation:orbd ${14 + r() * 10}s ease-in-out infinite;animation-delay:-${(r() * 12).toFixed(1)}s"></div>`; }).join('');
  }
  const bok = Array.from({ length: 28 }, (_, i) => { const sz = 8 + r() * 36, c = i % 3 === 0 ? '242,184,75' : '140,240,225'; return `<div class=bk style="left:${r() * 1040}px;top:${r() * 1880}px;width:${sz}px;height:${sz}px;background:radial-gradient(circle,rgba(${c},${.3 + r() * .4}),rgba(${c},0) 70%);animation:bokeh ${7 + r() * 9}s ease-in-out infinite;animation-delay:-${(r() * 12).toFixed(1)}s"></div>`; }).join('');
  const [c1, c2, c3] = kit.bg.c;
  return `<div class=bg0 style="background:linear-gradient(180deg,${c1} 0%,${c2} 42%,${c3} 100%)"></div><div class=bgglow style="background:radial-gradient(ellipse 85% 42% at 25% 18%,${t}40,transparent),radial-gradient(ellipse 75% 36% at 82% 78%,${a}28,transparent)"></div>${g}${bok}`;
}

const SOC = [
  `<svg viewBox="0 0 48 48" width=96 height=96><rect x=2 y=10 width=44 height=28 rx=9 fill="#FF0000"/><path d="M20 17v14l12-7z" fill="#fff"/></svg>`,
  `<svg viewBox="0 0 48 48" width=96 height=96><defs><linearGradient id=ig x1=0 y1=1 x2=1 y2=0><stop offset=0 stop-color="#FEDA75"/><stop offset=.35 stop-color="#FA7E1E"/><stop offset=.6 stop-color="#D62976"/><stop offset=1 stop-color="#4F5BD5"/></linearGradient></defs><rect x=3 y=3 width=42 height=42 rx=12 fill="url(#ig)"/><rect x=13 y=13 width=22 height=22 rx=7 fill=none stroke="#fff" stroke-width=3 /><circle cx=24 cy=24 r=5.500 fill=none stroke="#fff" stroke-width=3 /><circle cx=31 cy=17 r=1.800 fill="#fff"/></svg>`,
  `<svg viewBox="0 0 48 48" width=96 height=96><rect x=3 y=3 width=42 height=42 rx=9 fill="#0A66C2"/><rect x=11 y=19 width=5.500 height=18 fill="#fff"/><circle cx=13.800 cy=13.500 r=3.300 fill="#fff"/><path d="M21 19h5.200v2.600c1-1.800 3-3 5.600-3 5 0 6.200 3.200 6.200 7.600V37h-5.500v-9.200c0-2.200-.4-4-2.800-4-2.500 0-3.200 1.800-3.200 4.200V37H21z" fill="#fff"/></svg>`];
const CSS5 = `
:root{--fd:'Instrument Sans';--fk:'Instrument Sans';--tw:700;--kw:800;--tcase:none;--tls:-.01em;--kcase:none;--kls:-.03em;--a:#F2B84B;--t:#2EC4B6}
body{font-family:'Instrument Sans','Noto Sans Devanagari',FreeSans,sans-serif}
.bg0{position:absolute;inset:0}.bg0:after{display:none}
.bgglow{position:absolute;inset:0}
.fx{position:absolute;inset:0;width:1080px;height:1920px}
.orb{position:absolute;border-radius:50%}
.spd{position:absolute;height:3px;border-radius:3px}
.alarm{position:absolute;inset:0;background:radial-gradient(ellipse 70% 50% at 50% 50%,rgba(255,70,60,.32),transparent 70%);animation:alarmp 1.2s ease-in-out infinite}
.serif{font-family:'Newsreader','Liberation Serif',serif}
#ph{left:228px;top:395px;width:520px;height:1040px}
.top{left:48px;right:48px;top:104px;font-family:var(--fd),'Noto Sans Devanagari',sans-serif;font-weight:var(--tw);text-transform:var(--tcase);letter-spacing:var(--tls);font-size:64px;line-height:1.12;text-shadow:0 6px 30px rgba(0,0,0,.4)}
.top.hook{font-size:80px;line-height:1.06}
.tw.t{color:var(--t)}.tw.a{color:var(--a)}
.ts-mask .tw{display:inline-block;overflow:hidden;vertical-align:top;padding:.14em .03em .12em;margin:-.14em .1em -.12em;animation:none}
.ts-mask .tw i{display:inline-block;font-style:normal;animation:maskup .6s cubic-bezier(.16,1,.3,1) both}
.ts-pop .tw{animation:wpop .5s cubic-bezier(.2,.9,.3,1.3) both}
.ts-cut .tw{animation:wcut .3s steps(3) both}
.key{font-family:var(--fk),'Noto Sans Devanagari',sans-serif;font-weight:var(--kw);text-transform:var(--kcase);letter-spacing:var(--kls);left:20px;right:20px}
.key .lt{display:inline-block;animation:lrise .55s cubic-bezier(.2,.9,.2,1) both}
.k-glitch{animation:glit .6s steps(2) infinite}
.k-outline .ko{-webkit-text-stroke:3px currentColor;color:transparent}.k-outline .kf{position:absolute;left:0;top:0;right:0;animation:wipe .7s cubic-bezier(.2,.9,.2,1) both}
.pw{top:1490px}
.pillx{font-size:40px;border-color:var(--a)}
.pillx.solid{background:var(--a);color:#0B1A19;border-color:var(--a)}.pillx.solid svg{stroke:#0B1A19}
.pillx.line{background:transparent;border:none;border-bottom:5px solid var(--a);border-radius:0;box-shadow:none;padding:0 10px 6px}
.wmk{position:absolute;left:44px;top:42px;display:flex;align-items:center;gap:12px;font-size:22px;letter-spacing:.3em;font-weight:700;opacity:.9}
.badge{position:absolute;right:44px;top:46px;padding:10px 22px;border-radius:99px;border:2px solid var(--a);background:rgba(8,20,18,.6);font-size:24px;font-weight:800;letter-spacing:.14em;color:var(--a);font-family:'JetBrains Mono','Instrument Sans',monospace}
.disc{bottom:34px;font-size:21px}
.olg{left:130px;top:250px;width:820px}
.ocard{position:absolute;left:90px;right:90px;height:84px;border-radius:99px;display:flex;align-items:center;gap:22px;padding:0 34px;background:rgba(10,22,20,.7);border:2.5px solid rgba(255,255,255,.18);font-size:36px;font-weight:700}
.cta{position:absolute;left:110px;right:110px;top:1080px;height:150px;border-radius:99px;background:var(--a);color:#0B1A19;display:flex;align-items:center;justify-content:center;gap:24px;font-size:66px;font-weight:800;letter-spacing:-.02em;box-shadow:0 0 90px var(--a),0 20px 60px rgba(0,0,0,.4);font-family:var(--fk),'Instrument Sans',sans-serif}
.cta2{position:absolute;left:0;right:0;text-align:center;font-size:50px;font-weight:700}
.foot{top:1560px}
@keyframes maskup{from{transform:translateY(115%)}to{transform:none}}
@keyframes wpop{0%{opacity:0;transform:scale(.4) rotate(-6deg)}70%{opacity:1;transform:scale(1.1) rotate(1deg)}100%{opacity:1;transform:none}}
@keyframes wcut{from{opacity:0;letter-spacing:.3em}to{opacity:1;letter-spacing:0}}
@keyframes lrise{from{opacity:0;transform:translateY(80px) scale(.8)}to{opacity:1;transform:none}}
@keyframes glit{0%{text-shadow:5px 0 #ff2d55,-5px 0 #00e5ff}50%{text-shadow:-4px 2px #ff2d55,4px -2px #00e5ff}100%{text-shadow:3px -2px #ff2d55,-3px 2px #00e5ff}}
@keyframes wipe{from{clip-path:inset(0 100% 0 0)}to{clip-path:inset(0 0 0 0)}}
@keyframes gridm{from{transform:translateY(0)}to{transform:translateY(96px)}}
@keyframes ringx{0%{transform:scale(.15);opacity:.55}100%{transform:scale(2.4);opacity:0}}
@keyframes hexf{0%,100%{transform:translateY(0) rotate(0)}50%{transform:translateY(-70px) rotate(60deg)}}
@keyframes orb360{to{transform:rotate(360deg)}}
@keyframes pulsx{0%,100%{opacity:.3;transform:scale(1)}50%{opacity:.95;transform:scale(1.8)}}
@keyframes spd{from{transform:translateX(0)}to{transform:translateX(-1300px)}}
@keyframes alarmp{0%,100%{opacity:.25}50%{opacity:1}}
@keyframes orbd{0%,100%{transform:translate(0,0)}50%{transform:translate(90px,-120px)}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes strike{from{width:0}to{width:100%}}
@keyframes drawl{to{stroke-dashoffset:0}}
`;

const SCRIPT5 = B4.SCRIPT + `
function clocks(t){document.querySelectorAll('[data-clock]').forEach(e=>{const s=+e.dataset.clock,t0=+e.dataset.t0||0,rate=+e.dataset.rate||1,left=Math.max(0,s-Math.max(0,t-t0)*rate),m=Math.floor(left/60),x=Math.floor(left%60);e.textContent=String(m).padStart(2,'0')+':'+String(x).padStart(2,'0');});document.querySelectorAll('[data-count]').forEach(e=>{const f=+e.dataset.from||0,to=+e.dataset.count,dl=+e.dataset.delay||0,du=+e.dataset.dur||1,k=Math.min(1,Math.max(0,(t-dl)/du));e.textContent=Math.round(f+(to-f)*(1-Math.pow(1-k,3)))+(e.dataset.suffix||'');});}
const _setT=setT;setT=function(t){_setT(t);clocks(t);};
function fit(){document.querySelectorAll('.key').forEach(e=>{let fs=parseFloat(e.style.fontSize),g=0;const w=()=>{const r=document.createRange();r.selectNodeContents(e);return r.getBoundingClientRect().width;};while(w()>960&&fs>46&&g++<80){fs-=4;e.style.fontSize=fs+'px';}});
 document.querySelectorAll('.top').forEach(e=>{let fs=parseFloat(getComputedStyle(e).fontSize),g=0;const lim=e.classList.contains('hook')?236:176;while(e.offsetHeight>lim&&fs>36&&g++<80){fs-=2;e.style.fontSize=fs+'px';}});}
const _prep=prep;prep=function(){_prep();fit();};
`;

// ---------- the builder ----------
function keyHTML(kit, text, col, size, a, e, top) {
  const out = { t: e - .25, o: 1 }; const end = { t: e + .05, o: 0, b: 12, y: -26 };
  let keys, inner = text, ks = /[^\x00-\x7F]/.test(text) && ['letters', 'outline'].includes(kit.ks) ? 'blur' : kit.ks, cls = `key k-${ks}`;
  if (ks === 'stamp') keys = [{ t: a - .01, s: 2.8, o: 0, rz: -10, b: 12 }, { t: a + .3, s: 1, o: 1, rz: 0, b: 0, e: 'out' }, out, { ...end, s: .9 }];
  else if (ks === 'slide') keys = [{ t: a - .01, x: -900, o: 0, b: 14 }, { t: a + .45, x: 0, o: 1, b: 0, e: 'out' }, { t: e - .25, x: 0, o: 1 }, { t: e + .05, x: 900, o: 0, b: 14 }];
  else if (ks === 'letters') { keys = [{ t: a - .01, o: 1 }, out, end]; inner = [...text].map((c, i) => c === ' ' ? ' ' : `<span class=lt style="animation-delay:${r2(a + i * .035)}s">${c}</span>`).join(''); }
  else if (ks === 'outline') { keys = [{ t: a - .01, o: 1 }, out, end]; inner = `<span style="position:relative;display:inline-block"><span class=ko>${text}</span><span class=kf style="color:${col};animation-delay:${r2(a)}s">${text}</span></span>`; }
  else keys = [{ t: a - .01, y: 50, b: 20, o: 0, s: .96 }, { t: a + .5, y: 0, b: 0, o: 1, s: 1, e: 'out' }, out, end];
  return `<div class="${cls}" style="top:${top}px;font-size:${size}px;color:${col}" ${K(keys)}>${inner}</div>`;
}

function build(n, spec, vo, kit) {
  const N = spec.beats.length; if (vo.segs.length !== N) throw new Error(`post ${n}: ${vo.segs.length} segments vs ${N} beats`);
  const B = vo.segs.map((s, i) => r2(i === 0 ? 0.08 : VO0 + s[0] - 0.14)), total = r2(VO0 + vo.dur + TAIL);
  const E = B.map((b, i) => (i < N - 1 ? B[i + 1] : total));
  const EV = []; const ev = (type, t, g = 1) => EV.push({ type, t: r2(t), g });
  const ctx = { B, E, ev };
  // phone poses
  const poses = { flat: { s: 1 }, hero: { rx: 16, ry: -28, rz: -6, s: .93, x: -14 }, left: { rx: 9, ry: -22, rz: -3, s: .97 }, right: { rx: 9, ry: 22, rz: 3, s: .97 }, float: { rx: 14, ry: 16, rz: -8, s: .94, y: -8 }, close: { s: 1.1, y: -24 }, low: { rx: 18, ry: -12, rz: 4, s: .9, y: 26 }, back: { rx: -8, ry: 18, rz: 5, s: .95 }, spin: { rx: 6, ry: -34, rz: 2, s: .92 }, tilt: { rx: 4, ry: 0, rz: -7, s: 1.02 } };
  const P = (name, extra = {}) => { const b = { x: 0, y: 0, z: 0, rx: 0, ry: 0, rz: 0, s: 1, o: 1, b: 0, ...(poses[name] || poses.flat) }; b.s = r2(b.s * SC); return { ...b, ...extra }; };
  const drift = p => ({ ...p, ry: p.ry + (p.ry > 0 ? -7 : 7), rz: p.rz * .4, s: r2(p.s * 1.045), y: p.y - 14, e: 'io' });
  const pk = [{ t: 0, ...P('hero', { o: 0, s: r2(.55 * SC), z: -420, b: 12, y: 160 }) }, { t: .75, ...P(spec.beats[0].pose || 'hero'), e: 'out' }];
  let prev = P(spec.beats[0].pose || 'hero'); let dr = drift(prev); pk.push({ t: E[0] - .1, ...dr }); prev = dr;
  spec.beats.forEach((b, i) => { if (i === 0 || i === N - 1) return; const pose = P(b.pose || 'flat'); pk.push({ t: B[i], ...prev }); pk.push({ t: B[i] + .85, ...pose, e: 'out' }); ev('whoosh', B[i] - .05, .8); const d2 = drift(pose); if (E[i] - B[i] > 1.6) { pk.push({ t: E[i] - .1, ...d2 }); prev = d2; } else prev = pose; });
  pk.push({ t: B[N - 1] - .1, ...prev }); pk.push({ t: B[N - 1] + .55, ...P('low', { y: 520, s: r2(.6 * SC), o: 0, b: 12 }), e: 'out' });
  ev('whoosh', .05, .9); ev('hit', .25, .7);
  const scr = spec.screens.map(sc => { const a = B[sc.from], b = E[sc.to]; return `<div class=scr ${K([{ t: a - .05, o: 0 }, { t: a + .35, o: 1, e: 'out' }, { t: b - .05, o: 1 }, { t: b + .35, o: 0 }])}>${sc.html(ctx)}</div>`; }).join('');
  const ph = `<div class="abs" id=ph ${K(pk)}><div class=bezel></div><div class=screen>${scr}</div><div class=gloss></div></div>`;
  // fragments
  const SLOTS = [[-76, 440, -60, -10], [736, 390, 140, 9], [-46, 740, 40, 6], [748, 690, -80, -7], [-66, 1030, 90, -5], [738, 980, 20, 8], [-36, 1290, -40, 7], [758, 1230, 110, -9]];
  let frs = '';
  (spec.intro || []).slice(0, 8).forEach((h, i) => { const s = SLOTS[i], tin = .15 + i * .07, tout = B[2] + .3 + i * .1; frs += `<div class=abs ${K([{ t: tin - .01, x: s[0] + (s[0] < 300 ? -320 : 320), y: s[1] + 90, z: s[2] - 900, rz: s[3] + 14, o: 0, b: 16 }, { t: tin + .9, x: s[0], y: s[1], z: s[2], rz: s[3], o: 1, b: Math.abs(s[2]) > 100 ? 3 : 1, e: 'out' }, { t: tout - .6, x: s[0] + (s[0] < 300 ? -14 : 14), y: s[1] - 24, z: s[2], rz: s[3], o: 1, b: 2 }, { t: tout, x: s[0] + (s[0] < 300 ? -160 : 160), y: s[1] - 80, z: s[2] + 220, rz: s[3], o: 0, b: 14 }])}>${h}</div>`; });
  (spec.frags || []).forEach(f => { const a = B[f.beat], bEnd = E[f.to != null ? f.to : f.beat], s = f.pos; frs += `<div class=abs ${K([{ t: a, x: s[0] + (s[0] < 300 ? -260 : 260), y: s[1] + 40, z: s[2] - 600, rz: s[3] + 10, o: 0, b: 14 }, { t: a + .8, x: s[0], y: s[1], z: s[2], rz: s[3], o: 1, b: 1.5, e: 'out' }, { t: bEnd - .5, x: s[0], y: s[1] - 20, z: s[2], rz: s[3], o: 1, b: 1.5 }, { t: bEnd, x: s[0] + (s[0] < 300 ? -140 : 140), y: s[1] - 60, z: s[2] + 160, rz: s[3], o: 0, b: 12 }])}>${f.html}</div>`; ev('pop', a + .5, .7); });
  const stageX = (spec.stageX || []).map(f => f(ctx)).join(''), overX = (spec.overX || []).map(f => f(ctx)).join('');
  // top text
  const groups = []; let cur = null;
  spec.beats.forEach((b, i) => {
    if (i === N - 1) { if (cur) { cur.end = B[i]; groups.push(cur); cur = null; } return; }
    const seg = vo.segs[i], dur = seg[1] - seg[0];
    const addWords = text => { const ws = []; let mode = ''; for (const part of text.split(/(\*|~)/)) { if (part === '*') { mode = mode === 't' ? '' : 't'; continue; } if (part === '~') { mode = mode === 'a' ? '' : 'a'; continue; } part.split(/\s+/).filter(Boolean).forEach(w => ws.push({ w, m: mode })); } const gap = Math.min(.15, dur * .7 / Math.max(1, ws.length)); ws.forEach((w, k) => { cur.words.push({ w: w.w, m: w.m, t: r2(B[i] + .12 + k * gap) }); ev('tick', B[i] + .12 + k * gap, .5); }); };
    if (b.top != null) { if (cur) { cur.end = B[i]; groups.push(cur); } cur = { t: B[i], words: [], end: total, hook: i === 0 }; addWords(b.top); } else if (b.add) addWords(b.add);
  });
  if (cur) { cur.end = cur.end || B[N - 1]; groups.push(cur); }
  const tops = groups.map(g => `<div class="top ts-${kit.ts}${g.hook ? ' hook' : ''}" ${K([{ t: g.t - .01, o: 0 }, { t: g.t, o: 1 }, { t: g.end - .3, o: 1 }, { t: g.end, o: 0 }])}>${g.words.map(w => kit.ts === 'mask' ? `<span class="tw ${w.m}"><i style="animation-delay:${w.t}s">${w.w}</i></span>` : `<span class="tw ${w.m}" style="animation-delay:${w.t}s">${w.w}</span>`).join(' ')}</div>`).join('');
  // keys, pills, badges
  let keys = '', pills = '', badges = '';
  spec.beats.forEach((b, i) => {
    if (i === N - 1) return;
    if (b.key) { const [text, col] = b.key, size = kit.keyMax || 190; keys += keyHTML(kit, text, col, size, B[i] + .12, E[i], 1590); ev('hit', B[i] + .12, .7); }
    if (b.pill) { const [icn, label] = b.pill, a = B[i] + .3, e = E[i]; pills += `<div class=pw><div class="pillx ${kit.pill || ''}" ${K([{ t: a - .01, y: 40, o: 0, s: .9, b: 8 }, { t: a + .45, y: 0, o: 1, s: 1, b: 0, e: 'out' }, { t: e - .3, o: 1, b: 0 }, { t: e + .05, y: -20, o: 0, b: 6 }])}>${ico(icn, 44)}<span>${label}</span></div></div>`; ev('pop', a, .8); }
    if (b.badge) badges += `<div class=badge ${K([{ t: B[i] + .05, o: 0, y: -16 }, { t: B[i] + .4, o: 1, y: 0, e: 'out' }, { t: E[i] - .25, o: 1 }, { t: E[i] + .02, o: 0 }])}>${b.badge.clock ? `<span data-clock="${b.badge.clock}" data-t0="${B[i]}" data-rate="${b.badge.rate || 6}">10:00</span>` : b.badge}</div>`;
  });
  // outro
  const t0 = B[N - 1], ou = spec.outro; let outro = `<div class=olg ${K([{ t: t0 - .01, o: 0, s: .85, b: 14 }, { t: t0 + .6, o: 1, s: 1, b: 0, e: 'out' }])}><img src="${LOGO}" style="width:820px"></div>`;
  ev('chime', t0 + .35, 1); ev('riser', t0 - .9, .8);
  ou.pills.slice(0, 3).forEach((p, k) => { const a = t0 + .7 + k * .35; outro += `<div class=ocard style="top:${640 + k * 104}px" ${K([{ t: a - .01, y: 40, o: 0, s: .94 }, { t: a + .45, y: 0, o: 1, s: 1, e: 'out' }])}>${ico(p[0], 38)}<span>${p[1]}</span></div>`; ev('pop', a, .8); });
  const tc = t0 + .7 + ou.pills.slice(0, 3).length * .35 + .25;
  outro += `<div class=cta ${K([{ t: tc - .01, y: 60, o: 0, s: .8, b: 14 }, { t: tc + .5, y: 0, o: 1, s: 1, b: 0, e: 'out' }])}>${ico('trend', 60).replace(/#F2B84B/g, '#0B1A19')}<span>${ou.cta || 'Try Rohini AI'}</span></div>
   <div class=cta2 style="top:1270px" ${K([{ t: tc + .35, o: 0, y: 24 }, { t: tc + .8, o: 1, y: 0, e: 'out' }])}>Link in bio <span style="color:var(--a)">↑</span></div>
   <div style="position:absolute;left:0;right:0;top:1350px;display:flex;justify-content:center;gap:44px">${SOC.map((h, k) => `<div style="width:96px;height:96px" ${K([{ t: tc + .45 + k * .15, o: 0, s: .3, y: 20 }, { t: tc + .85 + k * .15, o: 1, s: 1, y: 0, e: 'out' }])}>${h}</div>`).join('')}</div>
   <div class=cta2 style="top:1472px;font-size:40px;color:rgba(244,247,246,.85);font-weight:700;letter-spacing:.02em" ${K([{ t: tc + .9, o: 0, y: 16 }, { t: tc + 1.3, o: 1, y: 0, e: 'out' }])}>${HANDLE}</div>
   <div class=foot ${K([{ t: tc + .6, o: 0 }, { t: tc + 1.2, o: 1 }])}>A second-opinion preparation tool.<br>Not a replacement for a doctor.</div>`;
  ev('hit', tc, .9);
  const disc = `<div class=disc ${K([{ t: 0, o: 0 }, { t: 1.2, o: 1 }, { t: t0 - .1, o: 1 }, { t: t0 + .3, o: 0 }])}>Not a doctor · Not a replacement for a doctor</div>`;
  const wmk = `<div class=wmk>${icon(50)}<span>ROHINI AI</span></div>`;
  const css = `${fontCss(kit)}${B4.CSS}${CSS5}:root{--fd:'${kit.top.fam}';--fk:'${kit.key.fam}';--tw:${kit.top.w};--kw:${kit.key.w};--tcase:${kit.top.case || 'none'};--kcase:${kit.key.case || 'none'};--tls:${kit.top.ls || '-.01em'};--kls:${kit.key.ls || '-.03em'};--a:${kit.a};--t:${kit.t}}`;
  const doc = `<!doctype html><html><head><meta charset=utf-8><style>${css}</style></head><body>${bgLayers(kit, n)}<div class=stage>${stageX}${ph}${frs}</div>${overX}${tops}${keys}${pills}${wmk}${badges}${outro}${disc}<div class=vig></div><script>${SCRIPT5}</script></body></html>`;
  return { doc, total, B, E, EV, ctx };
}
module.exports = { build, OUT, FPS, VO0, S, FR, icon, ico, IC, K, r2, HANDLE, fontCss, CSS5, bgLayers };
