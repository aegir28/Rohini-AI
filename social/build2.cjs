// Rohini AI v2: animated, voiced, scored videos (posts 2-12).
//   node build2.cjs plan            -> out2/plan.json (voiceover lines)
//   node build2.cjs render [posts]  -> silent animated mp4 per post (uses plan.json durations)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), { spawn } = require('child_process');
const OUT = path.join(__dirname, 'out2');
const BRAND = '/home/user/sevoai/design/brand';
const uri = f => 'data:image/svg+xml;base64,' + fs.readFileSync(`${BRAND}/${f}`).toString('base64');
const GRAIN = 'data:image/png;base64,' + fs.readFileSync(path.join(__dirname, 'assets/grain.png')).toString('base64');
const LN = [[250, 184, 525, 184], [199, 240, 199, 436], [240, 225, 392, 370], [545, 235, 466, 360], [470, 452, 565, 570]], ND = [[200, 185], [576, 185], [435, 408], [200, 495], [602, 616]];
function logoIcon(size, { anim = false, mono = false, delay = 0 } = {}) {
  const am = mono ? '#F7FAF9' : '#FDB93B';
  return `<svg viewBox="110 110 580 580" width=${size} height=${size}>${LN.map((l, i) => `<line x1=${l[0]} y1=${l[1]} x2=${l[2]} y2=${l[3]} stroke="#F7FAF9" stroke-width=22 stroke-linecap=round pathLength=1 ${anim ? `style="stroke-dasharray:1;stroke-dashoffset:1;animation:draw1 .5s ${delay + .3 + i * .12}s ease-out both"` : ''}/>`).join('')}${ND.map((n, i) => `<circle cx=${n[0]} cy=${n[1]} r=46 fill="${am}" ${anim ? `style="transform-box:fill-box;transform-origin:center;animation:pop .5s ${delay + i * .12}s cubic-bezier(.2,.9,.3,1.3) both"` : ''}/>`).join('')}</svg>`;
}
const WAITLIST = process.env.WAITLIST || '';
const HANDLE = '@ai.rohinicorp';
const FPS = 30;

// ---------- text helpers ----------
const fmt = s => s.replace(/\*(.+?)\*/g, '<span class=a>$1</span>').replace(/~(.+?)~/g, '<span class=t>$1</span>').replace(/\n/g, '<br>');
const K = t => `<div class=kick>${fmt(t)}</div>`;
const H = (t, c = 'h1') => `<div class=${c}>${fmt(t)}</div>`;
const S = t => `<div class=sub>${fmt(t)}</div>`;
const main = (c, cls = '') => `<div class="main ${cls}">${c}</div>`;

// ---------- svg bits ----------
const NO = (s = 76) => `<svg viewBox="0 0 48 48" width=${s} height=${s}><circle cx=24 cy=24 r=22 fill="#FF6B6B"/><path d="M15 15L33 33M33 15L15 33" stroke="#0B1A19" stroke-width=5 stroke-linecap=round /></svg>`;
const YES = (s = 76) => `<svg viewBox="0 0 48 48" width=${s} height=${s}><circle cx=24 cy=24 r=22 fill="#2EC4B6"/><path class=draw d="M13 25l8 8 14-16" stroke="#0B1A19" stroke-width=5 fill=none stroke-linecap=round stroke-linejoin=round /></svg>`;
const ARROW = `<svg class=bounce viewBox="0 0 48 64" width=60 height=80><path d="M24 4v48M8 38l16 18 16-18" stroke="var(--a)" stroke-width=6 fill=none stroke-linecap=round stroke-linejoin=round /></svg>`;

function avatar(kind = 'you', mood = 'neutral', w = 380) {
  const P = {
    you: { skin: '#E0A27A', hair: '#17171d', top: '#2EC4B6', hs: 'short' },
    papa: { skin: '#D9996F', hair: '#cfd3d6', top: '#8a6f5a', hs: 'bald', glasses: 1 },
    mom: { skin: '#DFA074', hair: '#cfd3d6', top: '#C9506B', hs: 'bun' },
    doc: { skin: '#C98B62', hair: '#2a1a14', top: '#F4F7F6', hs: 'bun', coat: 1 },
  }[kind];
  const hair = { short: `<path d="M78 142C72 68 120 52 150 52C188 52 230 70 222 142C205 104 178 94 150 94C120 94 96 104 78 142Z" fill="${P.hair}"/>`,
    bald: `<path d="M80 140C78 110 86 100 96 96C88 110 86 125 88 142Z M220 140C222 110 214 100 204 96C212 110 214 125 212 142Z" fill="${P.hair}"/>`,
    bun: `<circle cx=150 cy=42 r=30 fill="${P.hair}"/><path d="M78 142C72 74 118 56 150 56C186 56 230 74 222 142C205 108 178 98 150 98C120 98 96 108 78 142Z" fill="${P.hair}"/>` }[P.hs];
  const brows = { neutral: ['M100 126L140 126', 'M160 126L200 126'], worried: ['M100 130L142 118', 'M158 118L200 130'], happy: ['M100 126Q120 112 142 124', 'M158 124Q180 112 200 126'], thinking: ['M100 122L140 128', 'M160 120L200 116'] }[mood];
  const mouth = { neutral: 'M130 196Q150 202 170 196', worried: 'M130 204Q150 188 170 204', happy: 'M122 188Q150 222 178 188', thinking: 'M138 198L170 192' }[mood];
  const body = `<path d="M10 360C10 268 76 244 150 244C224 244 290 268 290 360Z" fill="${P.top}"/>` +
    (P.coat ? `<path d="M120 246L150 300L180 246" fill="#2EC4B6"/><path d="M104 252C96 320 140 336 152 300C164 336 208 320 196 252" fill="none" stroke="#0E7C74" stroke-width=7 stroke-linecap=round /><circle cx=152 cy=302 r=11 fill="#F2B84B"/>` : `<path d="M118 244Q150 280 182 244" fill="${P.skin}"/>`);
  return `<svg class="av" viewBox="0 0 300 360" width=${w} height=${w * 1.2}><g class=breath>${body}<rect x=128 y=200 width=44 height=56 rx=18 fill="${P.skin}"/>
   <circle cx=80 cy=156 r=13 fill="${P.skin}"/><circle cx=220 cy=156 r=13 fill="${P.skin}"/><ellipse cx=150 cy=150 rx=70 ry=80 fill="${P.skin}"/>${hair}
   ${mood === 'happy' ? '<circle cx=104 cy=176 r=12 fill="#ff8f8f" opacity=.45 /><circle cx=196 cy=176 r=12 fill="#ff8f8f" opacity=.45 />' : ''}
   <g class=eyes><circle cx=120 cy=152 r=8 fill="#0B1A19"/><circle cx=180 cy=152 r=8 fill="#0B1A19"/><circle cx=123 cy=149 r=2.6 fill="#fff"/><circle cx=183 cy=149 r=2.6 fill="#fff"/></g>
   ${P.glasses ? '<circle cx=120 cy=152 r=26 fill="none" stroke="#0B1A19" stroke-width=4 /><circle cx=180 cy=152 r=26 fill="none" stroke="#0B1A19" stroke-width=4 /><path d="M146 150H154" stroke="#0B1A19" stroke-width=4 />' : ''}
   <path d="${brows[0]}" stroke="${P.hair === '#cfd3d6' ? '#9aa0a4' : P.hair}" stroke-width=7 stroke-linecap=round fill=none /><path d="${brows[1]}" stroke="${P.hair === '#cfd3d6' ? '#9aa0a4' : P.hair}" stroke-width=7 stroke-linecap=round fill=none />
   <path d="${mouth}" stroke="#5a2a20" stroke-width=6 stroke-linecap=round fill=none />
   ${mood === 'worried' ? '<path class=sweat d="M236 110C246 128 250 136 244 146C236 154 224 146 228 134Z" fill="#7fd6ff"/>' : ''}</g></svg>`;
}
const bubble = (txt, side = 'l', color = '#1d3532') => `<div class="bubble ${side}" style="background:${color}">${txt}</div>`;
const pdfEl = (label, i, r) => `<div class=pdf style="--i:${i};--r:${r}deg"><b>PDF</b>${label}</div>`;

// ---------- CSS ----------
const CSS = `
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1920px}
:root{--a:#F2B84B;--t:#2EC4B6}
body{font-family:Inter,FreeSans,'Noto Color Emoji',sans-serif;color:#F4F7F6;position:relative;overflow:hidden;background:#0B1A19}
.bgfx{position:absolute;inset:0}.bgfx svg{position:absolute;inset:0}
.glow1{position:absolute;width:1300px;height:1300px;left:-420px;top:-380px;border-radius:50%;background:radial-gradient(closest-side,rgba(46,196,182,.26),transparent)}
.glow2{position:absolute;width:1100px;height:1100px;right:-480px;bottom:-250px;border-radius:50%;background:radial-gradient(closest-side,var(--ag),transparent)}
.brand{position:absolute;top:130px;left:80px;right:80px;display:flex;align-items:center;gap:22px;font-weight:700;letter-spacing:.28em;font-size:40px}
.brand svg{flex:none}.brand .ai{color:#2EC4B6}
.brand .tag{margin-left:auto;font-size:30px;letter-spacing:.12em;opacity:.55;font-weight:500}
.main{position:absolute;left:80px;right:80px;top:270px;height:950px;display:flex;flex-direction:column;justify-content:center;gap:40px}
.disc{position:absolute;left:80px;right:80px;bottom:462px;display:flex;justify-content:center}
.disc span{border:2px solid rgba(244,247,246,.28);background:rgba(11,26,25,.55);border-radius:100px;padding:16px 38px;font-size:32px;letter-spacing:.06em;font-weight:600;color:rgba(244,247,246,.85)}
.h1{font-size:136px;line-height:1.03;font-weight:800;letter-spacing:-.035em}
.h2{font-size:96px;line-height:1.08;font-weight:800;letter-spacing:-.03em}
.h3{font-size:68px;line-height:1.15;font-weight:700;letter-spacing:-.02em}
.hi .h1{font-size:112px;line-height:1.25;letter-spacing:0}.hi .h2{font-size:86px;line-height:1.3;letter-spacing:0}.hi .sub{line-height:1.45}
.sub{font-size:62px;line-height:1.3;font-weight:500;color:rgba(244,247,246,.8)}
.kick{font-size:34px;letter-spacing:.22em;text-transform:uppercase;font-weight:700;color:#2EC4B6}
.t{color:#2EC4B6}.a{color:var(--a)}
.card{background:rgba(244,247,246,.08);border:2px solid rgba(244,247,246,.18);border-radius:44px;padding:48px 52px;backdrop-filter:blur(2px)}
.pill{display:inline-flex;align-items:center;gap:20px;border-radius:100px;padding:26px 52px;font-weight:800;font-size:56px}
.pill.am{background:var(--a);color:#0B1A19}.pill.te{background:#2EC4B6;color:#0B1A19}.pill.gh{border:3px solid rgba(244,247,246,.35)}
.row{display:flex;align-items:center;gap:36px}.ctr{display:flex;flex-direction:column;align-items:center;text-align:center;gap:34px}
.wm{display:inline-block;overflow:hidden;vertical-align:top;padding:.14em .06em .2em;margin:-.14em -.06em -.2em}
.w{display:inline-block;transform:translateY(115%)}
.phone{width:660px;height:960px;border-radius:84px;border:10px solid #2c4a47;background:#07110f;margin:0 auto;padding:90px 34px 40px;position:relative;box-shadow:0 0 120px rgba(46,196,182,.25)}
.phone:before{content:'';position:absolute;top:26px;left:50%;margin-left:-70px;width:140px;height:30px;border-radius:20px;background:#2c4a47}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:26px 20px}
.pdf{background:#F4F7F6;color:#0B1A19;border-radius:14px;height:196px;position:relative;padding:18px 12px;font-size:19px;font-weight:700;text-align:center;display:flex;flex-direction:column;justify-content:flex-end;animation:drop .7s cubic-bezier(.3,1.4,.5,1) both;animation-delay:calc(var(--i)*.17s + .4s)}
.pdf b{position:absolute;top:0;left:0;right:0;height:62px;background:#FF6B6B;color:#fff;border-radius:14px 14px 0 0;font-size:26px;line-height:62px;letter-spacing:.1em}
.bubble{border-radius:36px 36px 36px 8px;padding:30px 40px;font-size:50px;line-height:1.3;font-weight:600;max-width:880px;position:relative}
.bubble.r{border-radius:36px 36px 8px 36px;align-self:flex-end}
.gauge{position:relative;height:150px;margin:40px 0 10px}
.gauge .track{position:absolute;left:0;right:0;top:56px;height:38px;border-radius:30px;background:rgba(244,247,246,.14)}
.gauge .band{position:absolute;top:56px;height:38px;border-radius:30px;background:#2EC4B6;transform-origin:left;animation:grow 1s .5s both}
.gauge .mk{position:absolute;top:20px;width:34px;height:110px;margin-left:-17px;border-radius:20px;background:var(--a);box-shadow:0 0 40px var(--a);animation:mkin 1.5s 1.3s cubic-bezier(.3,1.25,.5,1) both}
.lab{position:absolute;font-size:32px;font-weight:700;letter-spacing:.04em;white-space:nowrap}
.num{font-size:220px;font-weight:800;line-height:1;letter-spacing:-.05em}
.step{display:flex;gap:38px;align-items:center}
.circ{flex:none;width:120px;height:120px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:62px;font-weight:800;background:var(--a);color:#0B1A19}
.chip{display:inline-block;border-radius:14px;padding:8px 18px;font-size:27px;font-weight:700;background:rgba(46,196,182,.18);color:#2EC4B6;border:2px solid rgba(46,196,182,.5)}
.fict{display:inline-block;background:var(--a);color:#0B1A19;border-radius:12px;padding:10px 22px;font-size:28px;font-weight:800;letter-spacing:.12em}
.dots{display:flex;gap:16px}.dots i{width:22px;height:22px;border-radius:50%;background:rgba(244,247,246,.25)}.dots i.on{background:var(--a)}
.av{display:block;filter:drop-shadow(0 30px 40px rgba(0,0,0,.35))}
.breath{animation:breath 3.2s ease-in-out infinite;transform-origin:50% 100%;transform-box:fill-box}
.eyes{animation:blink 3.6s infinite;transform-origin:50% 50%;transform-box:fill-box}
.sweat{animation:sweat 1.4s ease-in infinite}
.draw{stroke-dasharray:120;stroke-dashoffset:120;animation:draw .6s .35s ease-out both}
.bounce{animation:bounce 1.1s ease-in-out infinite}
.float{animation:floaty 3s ease-in-out infinite}
.spin{animation:spin 14s linear infinite;transform-origin:50% 50%;transform-box:fill-box}
.pulse{animation:pulse 1.6s ease-in-out infinite;transform-origin:50% 50%;transform-box:fill-box}
.qm{position:absolute;font-weight:800;color:var(--a);animation:qm 2.6s ease-in-out infinite}
.fx-rise{animation:rise .65s cubic-bezier(.16,1,.3,1) both}
.fx-pop{animation:pop .6s cubic-bezier(.2,.9,.3,1.2) both}
.fx-flip{animation:flip .8s cubic-bezier(.2,.9,.2,1) both}
.fx-slide{animation:slide .7s cubic-bezier(.2,.9,.2,1) both}
.fx-stamp{animation:stamp .55s cubic-bezier(.3,1.4,.5,1) both}
.a{background:linear-gradient(var(--am),var(--am)) no-repeat 0 94%/0% .2em;animation:mark .6s ease-out both;border-radius:6px}
.prog{position:absolute;left:80px;right:80px;top:244px;height:6px;border-radius:6px;background:rgba(244,247,246,.15)}.prog i{display:block;height:100%;width:0;border-radius:6px;background:var(--a)}
.cap{position:absolute;left:50px;right:50px;top:1286px;height:132px}
.cp{display:none;position:absolute;inset:0;align-items:center;justify-content:center;flex-wrap:wrap;gap:6px;font-size:56px;font-weight:800;text-align:center;line-height:1.1;text-shadow:0 4px 18px rgba(0,0,0,.75)}
.hi .cp{font-size:54px}
.cp span{padding:2px 14px;border-radius:14px;color:#F4F7F6}.cp span.next{opacity:.5}.cp span.now{background:var(--a);color:#0B1A19;text-shadow:none}
.vig{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 45%,transparent 52%,rgba(0,0,0,.6) 100%);pointer-events:none}
.grain{position:absolute;left:-200px;top:-200px;width:1480px;height:2320px;background:url(${GRAIN});opacity:.06;mix-blend-mode:overlay;pointer-events:none}
.tr-panel{display:none;position:absolute;top:-200px;left:0;width:1700px;height:2320px;background:linear-gradient(90deg,#0B3C3A 0 70%,#0E7C74 70% 94%,var(--a) 94%)}
.tr-iris{display:none;position:absolute;left:-960px;top:-540px;width:3000px;height:3000px;border-radius:50%;background:radial-gradient(circle,#0E7C74,#0B3C3A);border:34px solid var(--a)}
.tr-bars{display:none;position:absolute;inset:0}.tr-bars i{position:absolute;left:0;width:1080px;height:385px;background:#0E7C74}.tr-bars i:nth-child(2n){background:#0B3C3A}.tr-bars i:nth-child(3){background:var(--a)}
.tr-icon{position:absolute;left:340px;top:780px;opacity:0}
.wordmark{font-size:92px;font-weight:800;letter-spacing:.22em;margin-right:-.22em;animation:rise .8s 1.1s cubic-bezier(.16,1,.3,1) both}
.tagline{font-size:34px;letter-spacing:.3em;text-transform:uppercase;color:rgba(244,247,246,.6);font-weight:500;animation:rise .8s 1.3s cubic-bezier(.16,1,.3,1) both}
.ringp{position:absolute;inset:0;border-radius:50%;border:4px solid var(--a);animation:ringp 2.2s ease-out infinite}
@keyframes ringp{0%{transform:scale(.8);opacity:.8}100%{transform:scale(1.7);opacity:0}}
@keyframes wrise{from{transform:translateY(115%)}to{transform:translateY(0)}}
@keyframes mark{to{background-size:100% .2em}}
@keyframes draw1{to{stroke-dashoffset:0}}
@keyframes rise{from{opacity:0;transform:translateY(70px) scale(.96)}to{opacity:1;transform:none}}
@keyframes pop{0%{opacity:0;transform:scale(.3)}70%{opacity:1;transform:scale(1.1)}100%{opacity:1;transform:scale(1)}}
@keyframes flip{from{opacity:0;transform:perspective(900px) rotateX(-85deg) translateY(80px)}to{opacity:1;transform:perspective(900px) rotateX(0)}}
@keyframes slide{from{opacity:0;transform:translateX(-160px)}to{opacity:1;transform:none}}
@keyframes stamp{0%{opacity:0;transform:scale(3.2) rotate(-14deg)}60%{opacity:1;transform:scale(.92) rotate(2deg)}100%{opacity:1;transform:scale(1) rotate(0)}}
@keyframes drop{from{opacity:0;transform:translateY(-700px) rotate(calc(var(--r)*5))}to{opacity:1;transform:rotate(var(--r))}}
@keyframes grow{from{transform:scaleX(0)}to{transform:scaleX(1)}}
@keyframes mkin{from{left:0}to{left:var(--to)}}
@keyframes draw{to{stroke-dashoffset:0}}
@keyframes breath{0%,100%{transform:scale(1,1)}50%{transform:scale(1.012,1.03)}}
@keyframes blink{0%,92%,100%{transform:scaleY(1)}95%{transform:scaleY(.08)}}
@keyframes sweat{0%{transform:translateY(0);opacity:1}100%{transform:translateY(40px);opacity:0}}
@keyframes bounce{0%,100%{transform:translateY(0)}50%{transform:translateY(14px)}}
@keyframes floaty{0%,100%{transform:translateY(0)}50%{transform:translateY(-22px)}}
@keyframes spin{to{transform:rotate(360deg)}}
@keyframes pulse{0%,100%{transform:scale(1)}50%{transform:scale(1.14)}}
@keyframes qm{0%{opacity:0;transform:translateY(40px) scale(.6)}30%{opacity:1}100%{opacity:0;transform:translateY(-120px) scale(1.2)}}
@keyframes bgrot{to{transform:rotate(360deg)}}
@keyframes bgpulse{0%,100%{opacity:.25;transform:scale(1)}50%{opacity:.9;transform:scale(1.8)}}
@keyframes bgring{0%{transform:scale(.15);opacity:.5}100%{transform:scale(2.3);opacity:0}}
@keyframes bggrid{from{transform:translateY(0)}to{transform:translateY(96px)}}
@keyframes bgwave{from{transform:translateX(0)}to{transform:translateX(-1080px)}}
@keyframes bgfall{from{transform:translateY(-120px) rotate(0)}to{transform:translateY(2060px) rotate(540deg)}}
@keyframes bghex{0%,100%{transform:translateY(0) rotate(0)}50%{transform:translateY(-70px) rotate(60deg)}}
`;

// ---------- animated backgrounds (continuous across scenes) ----------
function rng(seed) { let s = seed * 9301 + 49297; return () => (s = (s * 9301 + 49297) % 233280) / 233280; }
function bgfx(type, seed, a) {
  const r = rng(seed); let g = '';
  if (type === 'net') {
    const pts = Array.from({ length: 30 }, () => [r() * 1300 - 110, r() * 2100 - 90]);
    let l = ''; pts.forEach((p, i) => pts.forEach((q, j) => { if (j > i && Math.hypot(p[0] - q[0], p[1] - q[1]) < 330) l += `<line x1=${p[0]} y1=${p[1]} x2=${q[0]} y2=${q[1]} stroke="#F4F7F6" stroke-opacity=.08 stroke-width=2 />`; }));
    g = `<g style="transform-origin:540px 960px;animation:bgrot 90s linear infinite">${l}${pts.map((p, i) => `<circle cx=${p[0]} cy=${p[1]} r=${i % 5 === 0 ? 9 : 4} fill="${i % 5 === 0 ? a : '#2EC4B6'}" style="transform-box:fill-box;transform-origin:center;animation:bgpulse ${2 + r() * 3}s ease-in-out infinite;animation-delay:-${(r() * 4).toFixed(2)}s" />`).join('')}</g>`;
  } else if (type === 'rings') {
    g = Array.from({ length: 7 }, (_, i) => `<circle cx=540 cy=760 r=420 fill=none stroke="${i % 2 ? a : '#2EC4B6'}" stroke-width=3 style="transform-box:fill-box;transform-origin:center;animation:bgring 7s linear infinite;animation-delay:-${i}s" />`).join('');
  } else if (type === 'grid') {
    g = `<g style="animation:bggrid 3s linear infinite">${Array.from({ length: 24 }, (_, y) => Array.from({ length: 12 }, (_, x) => `<circle cx=${x * 96 + 24} cy=${y * 96 - 96} r=${(x + y) % 7 === 0 ? 5 : 3} fill="${(x + y) % 7 === 0 ? a : '#2EC4B6'}" fill-opacity=${(x + y) % 7 === 0 ? .55 : .22} />`).join('')).join('')}</g>`;
  } else if (type === 'hex') {
    g = Array.from({ length: 16 }, () => { const x = r() * 1080, y = r() * 1920, s = 40 + r() * 90, c = r() > .5 ? a : '#2EC4B6'; const p = Array.from({ length: 6 }, (_, k) => `${(x + s * Math.cos(k * Math.PI / 3)).toFixed(1)},${(y + s * Math.sin(k * Math.PI / 3)).toFixed(1)}`).join(' '); return `<polygon points="${p}" fill=none stroke="${c}" stroke-opacity=.3 stroke-width=3 style="transform-box:fill-box;transform-origin:center;animation:bghex ${6 + r() * 6}s ease-in-out infinite;animation-delay:-${(r() * 6).toFixed(1)}s" />`; }).join('');
  } else if (type === 'waves') {
    g = Array.from({ length: 6 }, (_, i) => { const y = 260 + i * 300, amp = 40 + i * 8; let d = `M0 ${y}`; for (let x = 0; x <= 2160; x += 20) d += `L${x} ${(y + Math.sin(x / 1080 * Math.PI * 2 * 2 + i) * amp).toFixed(1)}`; return `<path d="${d}" fill=none stroke="${i % 2 ? a : '#2EC4B6'}" stroke-opacity=.22 stroke-width=4 style="animation:bgwave ${14 + i * 3}s linear infinite" />`; }).join('');
  } else if (type === 'confetti') {
    g = Array.from({ length: 36 }, (_, i) => { const x = r() * 1080, s = 14 + r() * 22, c = [a, '#2EC4B6', '#F4F7F6', '#FF7AB6'][i % 4], d = 7 + r() * 7; const shape = i % 3 === 0 ? `<circle cx=${x} cy=0 r=${s / 2} fill="${c}"/>` : i % 3 === 1 ? `<rect x=${x} y=0 width=${s} height=${s * .5} rx=3 fill="${c}"/>` : `<polygon points="${x},0 ${x + s},0 ${x + s / 2},${s}" fill="${c}"/>`; return `<g style="transform-box:fill-box;transform-origin:center;opacity:.55;animation:bgfall ${d}s linear infinite;animation-delay:-${(r() * d).toFixed(1)}s">${shape}</g>`; }).join('');
  }
  return `<div class=bgfx><svg viewBox="0 0 1080 1920">${g}</svg></div>`;
}

const THEMES = {
  2: { bg: 'net', a: '#F2B84B' }, 3: { bg: 'rings', a: '#FF8A65' }, 4: { bg: 'grid', a: '#5CC8FF' }, 5: { bg: 'hex', a: '#B79CFF' },
  6: { bg: 'waves', a: '#B6E36B' }, 8: { bg: 'net', a: '#FF7AB6' }, 9: { bg: 'net', a: '#F2B84B' }, 10: { bg: 'rings', a: '#2EC4B6' },
  11: { bg: 'hex', a: '#FF8A65' }, 12: { bg: 'confetti', a: '#F2B84B' },
};

const SCRIPT = `
const E=x=>1-Math.pow(1-x,3),clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x));
window.CAPS=[];
function setCaps(pages){window.CAPS=pages;const box=document.querySelector('.cap');box.innerHTML='';pages.forEach(p=>{const d=document.createElement('div');d.className='cp';p.words.forEach(w=>{const s=document.createElement('span');s.textContent=w.w;d.appendChild(s);w.el=s;});box.appendChild(d);p.el=d;});}
function setT(t,T0,d,o){
  document.getAnimations().forEach(a=>{a.pause();const el=a.effect&&a.effect.target;const bg=el&&el.closest&&el.closest('.bgfx');a.currentTime=(bg?T0*1000:0)+t*1000;});
  document.querySelectorAll('[data-count]').forEach(e=>{const f=+e.dataset.from||0,to=+e.dataset.count,dl=+e.dataset.delay||0,du=+e.dataset.dur||1;const k=Math.min(1,Math.max(0,(t-dl)/du));e.textContent=Math.round(f+(to-f)*(1-Math.pow(1-k,3)))+(e.dataset.suffix||'');});
  const z=1+0.045*clamp(t/d);
  document.querySelectorAll('.main').forEach(m=>{m.style.transform='scale('+z+')';});
  document.querySelector('.prog i').style.width=(100*(T0+t)/o.total)+'%';
  window.CAPS.forEach((p,i)=>{const on=t>=p.t0-0.02&&t<p.t1;p.el.style.display=on?'flex':'none';if(on)p.words.forEach(w=>{w.el.className=t>=w.t1?'past':(t>=w.t0?'now':'next');});});
  const inP=o.first?1:clamp(t/0.34),outK=o.last?0:clamp((t-(d-0.34))/0.34);
  const P=document.querySelector('.tr-panel'),I=document.querySelector('.tr-iris'),BW=document.querySelector('.tr-bars'),IC=document.querySelector('.tr-icon');
  P.style.display=I.style.display=BW.style.display='none';IC.style.opacity=0;
  if((!o.first&&inP<1)||outK>0){
    if(o.tr==='panel'){P.style.display='block';const X=outK>0?-1900+1590*E(outK):-310+1410*E(inP);P.style.transform='translateX('+X+'px) skewX(-14deg)';IC.style.opacity=clamp(1-Math.abs(X+310)/650);}
    else if(o.tr==='iris'){I.style.display='block';const sc=outK>0?E(outK):1-E(inP);I.style.transform='scale('+sc+')';IC.style.opacity=clamp((sc-0.55)/0.4);}
    else{BW.style.display='block';BW.querySelectorAll('i').forEach((b,i)=>{if(outK>0){const q=E(clamp((outK-i*0.1)/0.6));b.style.transformOrigin='left center';b.style.transform='scaleX('+q+')';}else{const q=E(clamp((inP-i*0.1)/0.6));b.style.transformOrigin='right center';b.style.transform='scaleX('+(1-q)+')';}});IC.style.opacity=outK>0?clamp((outK-.5)*2):clamp(1-inP*2);}
  }
  const f=Math.floor(t*30);document.querySelector('.grain').style.transform='translate('+((f*37)%180)+'px,'+((f*91)%180)+'px)';
}
function prep(){
  const split=el=>{const walk=n=>{[...n.childNodes].forEach(c=>{if(c.nodeType===3){const fr=document.createDocumentFragment();c.textContent.split(/(\\s+)/).forEach(tok=>{if(!tok.trim())fr.appendChild(document.createTextNode(tok));else{const wm=document.createElement('span');wm.className='wm';const s=document.createElement('span');s.className='w';s.textContent=tok;wm.appendChild(s);fr.appendChild(wm);}});c.replaceWith(fr);}else if(c.nodeType===1&&c.tagName!=='BR'&&!c.closest('svg')&&!c.classList.contains('wm'))walk(c);});};walk(el);};
  window.reveals=[];
  document.querySelectorAll('.main').forEach(m=>{let cur=0.42;
    [...m.children].forEach(c=>{
      const heads=[...(c.matches('.h1,.h2,.h3,.sub,.kick')?[c]:[]),...c.querySelectorAll('.h1,.h2,.h3,.sub')];
      const isHead=c.matches('.h1,.h2,.h3,.sub,.kick');const fx=c.dataset.fx;
      if(fx==='none')return;
      if(!isHead){c.classList.add(fx?'fx-'+fx:'fx-rise');c.style.animationDelay=cur+'s';window.reveals.push(cur);}
      heads.forEach(h=>split(h));
      let k=0;heads.forEach(h=>{h.querySelectorAll('.w').forEach(w=>{const dl=cur+(isHead?0:0.2)+k*0.075;w.style.animation='wrise .65s cubic-bezier(.16,1,.3,1) both';w.style.animationDelay=dl+'s';k++;});h.querySelectorAll('.a').forEach(a=>{const w=a.querySelector('.w');if(w)a.style.animationDelay=(parseFloat(w.style.animationDelay)+0.35)+'s';});});
      if(isHead)window.reveals.push(cur);
      cur+=Math.max(0.3,k*0.075+0.16);
    });
  });
}`;

function page(inner, { n = 2, lang = 'en', seed = 1 } = {}) {
  const th = THEMES[n] || THEMES[2];
  const dtxt = lang === 'hi' ? 'डॉक्टर नहीं हैं · डॉक्टर का विकल्प नहीं' : 'Not a doctor · Not a replacement for a doctor';
  return `<!doctype html><html><head><meta charset=utf-8><style>${CSS}:root{--a:${th.a};--ag:${th.a}22;--am:${th.a}66}</style></head><body class="${lang === 'hi' ? 'hi' : ''}">
${bgfx(th.bg, n * 7 + 3, th.a)}<div class=glow1></div><div class=glow2></div>
<div class=brand>${logoIcon(88)}<span>ROHINI <span class=ai>AI</span></span><span class=tag>${HANDLE}</span></div>
<div class=prog><i></i></div>
${inner}
<div class=cap></div>
<div class=disc><span>${dtxt}</span></div>
<div class=tr-panel></div><div class=tr-iris></div><div class=tr-bars><i style="top:0"></i><i style="top:384px"></i><i style="top:768px"></i><i style="top:1152px"></i><i style="top:1536px"></i></div>
<div class=tr-icon>${logoIcon(400, { mono: true })}</div>
<div class=vig></div><div class=grain></div><script>${SCRIPT}</script></body></html>`;
}

// ---------- reusable scene visuals ----------
const endCard = (line, hi = false) => main(`<div class=ctr style="gap:24px"><div data-fx=none style="position:relative;width:360px;height:360px"><div class=ringp style="animation-delay:.9s"></div><div class=ringp style="animation-delay:1.9s"></div>${logoIcon(360, { anim: true, delay: .35 })}</div>
 <div class=wordmark data-fx=none>ROHINI <span class=t>AI</span></div><div class=tagline data-fx=none>Help your doctor help you</div>
 <div class="pill am pulse" data-fx=pop style="margin-top:14px;animation-delay:1.5s">${hi ? 'वेटलिस्ट जॉइन करें' : 'Join the waitlist'}</div><div class=sub style="color:#F4F7F6;font-size:46px">${line}</div><div class=sub style="font-size:38px">${hi ? 'लिंक bio में' : 'Link in bio'} · ${HANDLE}</div></div>`);
const T = (h, c = 'h1', s = '', k = '') => main(`${k ? K(k) : ''}${H(h, c)}${s ? S(s) : ''}`);
const avScene = (kind, mood, head, c = 'h2', extra = '') => main(`<div class=float style="align-self:center;position:relative" data-fx=pop>${avatar(kind, mood, 340)}${extra}</div>${H(head, c)}`);

function gaugeBlock(withMarker = true) {
  const x = v => ((v - 60) / 80) * 960;
  return `<div class=card style="padding:60px 50px 40px"><div class=gauge><div class=track></div><div class=band style="left:${x(70)}px;width:${x(99) - x(70)}px"></div>
   <div class=lab style="left:${x(70)}px;top:104px;color:#2EC4B6">70</div><div class=lab style="left:${x(99) - 30}px;top:104px;color:#2EC4B6">99</div>
   ${withMarker ? `<div class=mk style="--to:${x(112)}px"></div>` : ''}</div>
   <div class=lab style="position:static;margin-top:24px;font-size:34px;color:rgba(244,247,246,.7)">${withMarker ? '<span class=a>● Your value</span> &nbsp; ' : ''}<span class=t>● Normal range</span></div></div>`;
}
const sideBySide = (hi = false) => `<div class=row style="gap:30px;align-items:stretch"><div class="card ctr" style="flex:1;gap:10px"><div class=kick style="color:var(--a);font-size:28px">${hi ? 'आपकी value' : 'Your value'}</div><div class=num data-count=112 data-from=60 data-delay=.4 data-dur=1.2 style="color:var(--a);font-size:180px">60</div></div>
 <div class="card ctr" style="flex:1;gap:10px"><div class=kick style="font-size:28px">Normal range</div><div class=num style="color:#2EC4B6;font-size:140px;padding-top:26px">70–99</div></div></div>`;

const qCard = (i, q) => main(`<div class=kick>Question ${i} of 5</div><div class=card data-fx=flip style="padding:60px 56px"><div class=h2>${fmt(q)}</div></div><div class=dots>${[1, 2, 3, 4, 5].map(k => `<i class="${k <= i ? 'on' : ''}"></i>`).join('')}</div>`);

const scene = (vo, min, h, o = {}) => ({ vo, min, h, ...o });
const posts = [];

// ===== POST 2: family hook (net / amber) =====
posts.push({
  n: 2, slug: 'family-hook', music: 'pulse', scenes: [
    scene('POV. Your dad sends you twelve PDFs, and asks, what does this mean?', 4, main(`<div class=row data-fx=pop>${avatar('papa', 'neutral', 230)}<div><div class=kick>Papa · now</div></div></div>${bubble('📎 12 documents', 'l')}${bubble('Beta, what does this mean? 🙏', 'l')}`, '')),
    scene('Scans. Prescriptions. Old reports. All in one chat.', 4, main(`<div data-fx=none style="position:relative"><div class=phone><div class=grid>${['Lab_report', 'Scan_final(2)', 'Discharge', 'Prescription', 'Report_Jan', 'IMG_2041', 'Test_results', 'Summary_v3', 'Bill_scan', 'Report_old', 'WhatsApp_doc', 'Final_FINAL'].map((x, i) => pdfEl(x, i, ((i * 7) % 5) - 2)).join('')}</div></div></div>`)),
    scene('You want to help. But you don’t know what to ask the doctor.', 4.5, main(`<div style="position:relative;align-self:center" data-fx=pop>${avatar('you', 'worried', 330)}<div class=qm style="left:-20px;top:10px;font-size:110px">?</div><div class=qm style="right:-10px;top:-10px;font-size:140px;animation-delay:.7s">?</div><div class=qm style="right:40px;top:120px;font-size:90px;animation-delay:1.4s">?</div></div>${H('You want to help.\nBut what do you *ask the doctor?*', 'h2')}`)),
    scene('Rohini AI turns them into one simple summary, and your questions.', 5.5, main(`<div class=ctr><div class="pill gh" style="font-size:68px" data-fx=pop>12 PDFs</div>${ARROW}<div class="pill te" style="font-size:68px" data-fx=pop>1 simple summary</div>${ARROW}<div class="pill am" style="font-size:68px" data-fx=pop>Your questions</div></div>`)),
    scene('Launching soon. Link in bio.', 3.5, endCard('Launching soon'), { last: true }),
  ],
});

// ===== POST 3: never do (rings / coral) =====
const shield = `<svg class=float viewBox="0 0 120 140" width=300 height=350 style="align-self:center"><path class=draw d="M60 8L108 26V68C108 98 86 122 60 132C34 122 12 98 12 68V26Z" fill="rgba(46,196,182,.16)" stroke="#2EC4B6" stroke-width=6 stroke-linejoin=round style="stroke-dasharray:420;stroke-dashoffset:420;animation:draw 1.4s .3s ease-out both"/><path d="M60 40V86M37 63H83" stroke="var(--a)" stroke-width=10 stroke-linecap=round style="opacity:0;animation:pop .5s 1.4s both" /></svg>`;
const never = (w, k) => main(`<div class=kick>Rohini AI will never</div><div class=row style="gap:44px" data-fx=stamp>${NO(150)}<div class=h1 style="font-size:130px">${w}</div></div><div class=dots>${[1, 2, 3].map(i => `<i class="${i <= k ? 'on' : ''}"></i>`).join('')}</div>`);
posts.push({
  n: 3, slug: 'never-do', music: 'ambient', scenes: [
    scene('What Rohini AI will never do.', 4, main(`${shield}${H('What Rohini AI will *never* do.', 'h1')}`)),
    scene('Never diagnoses.', 2.6, never('Diagnose', 1)),
    scene('Never prescribes.', 2.6, never('Prescribe', 2)),
    scene('Never tells you to stop a medicine.', 3.4, never('Stop a medicine', 3)),
    scene('It helps you prepare. Your doctor decides.', 5, main(`<div class=row style="justify-content:center;gap:10px;align-items:flex-end"><div data-fx=slide>${avatar('you', 'happy', 300)}</div><div data-fx=pop style="margin-bottom:60px">${YES(110)}</div><div data-fx=slide>${avatar('doc', 'happy', 300)}</div></div>${H('It helps you ~prepare~.\nYour doctor *decides*.', 'h1')}`)),
    scene('Join the waitlist. Link in bio.', 3.5, endCard('Launching soon'), { last: true }),
  ],
});

// ===== POST 4: "high" on report (grid / sky) =====
posts.push({
  n: 4, slug: 'high-on-report', music: 'pulse', scenes: [
    scene('Your report says, high. High, compared to what?', 4, main(`<div style="align-self:center;position:relative" data-fx=pop>${avatar('you', 'thinking', 320)}<div class=qm style="right:-30px;top:-10px;font-size:130px">?</div></div>${H('Your report says *“high”*.\nHigh compared to ~what?~', 'h1')}`)),
    scene('Every lab prints a normal range, right next to your value.', 5, main(`${K('Example test · fictional')}${gaugeBlock(false)}${S('Every lab prints a ~normal range~ next to your value.')}`)),
    scene('A value outside it, is a reason to ask your doctor. Not to panic.', 5.4, main(`${K('Example test · fictional')}${gaugeBlock(true)}${S('Outside it is a reason to *ask your doctor*, not to panic.')}`)),
    scene('Ask: what does this mean for me?', 4, main(`<div class=row style="justify-content:center;align-items:flex-end" data-fx=pop>${avatar('you', 'neutral', 300)}${avatar('doc', 'happy', 300)}</div>${H('Ask: *“What does this mean for me?”*', 'h2')}`)),
    scene('Rohini AI shows both, side by side.', 5, main(`${K('Example test · fictional')}${sideBySide()}`)),
    scene('Launching soon. Link in bio.', 3.5, endCard('Launching soon'), { last: true }),
  ],
});

// ===== POST 5: 5 questions (hex / lilac) =====
const FQ = ['What is the *main finding?*', 'What *tests* do I still need?', 'What should I *watch for* at home?', 'When should I *come back?*', 'Is there anything I should *avoid?*'];
const FQV = ['One. What is the main finding?', 'Two. What tests do I still need?', 'Three. What should I watch for at home?', 'Four. When should I come back?', 'Five. Is there anything I should avoid?'];
posts.push({
  n: 5, slug: '5-questions', music: 'uplift', scenes: [
    scene('Five questions to ask, before you leave the doctor’s room.', 4.5, main(`<div class=row style="justify-content:center" data-fx=pop>${avatar('doc', 'happy', 330)}</div>${H('5 questions to ask before you *leave the doctor’s room.*', 'h2')}`)),
    ...FQ.map((q, i) => scene(FQV[i], 3.2, qCard(i + 1, q))),
    scene('Save this for your next visit.', 4.2, main(`<div class="ctr"><svg class=float viewBox="0 0 80 100" width=200 height=250 data-fx=pop><path d="M12 8H68V92L40 70L12 92Z" fill="var(--a)"/></svg>${H('*Save this* for your next visit.', 'h2')}${S('Rohini AI builds a personal list like this from your reports.')}</div>`)),
    scene('Launching soon. Link in bio.', 3.5, endCard('Launching soon'), { last: true }),
  ],
});

// ===== POST 6: Hindi (waves / lime) =====
posts.push({
  n: 6, slug: 'hindi-normal-range', lang: 'hi', music: 'ambient', scenes: [
    scene('', 4.6, main(`<div style="align-self:center;position:relative" data-fx=pop>${avatar('you', 'thinking', 300)}<div class=qm style="right:-30px;top:-10px;font-size:130px">?</div></div>${H('रिपोर्ट में *‘normal range’* क्या होती है?', 'h1')}`), { tts: 'रिपोर्ट में नॉर्मल रेंज क्या होती है?' }),
    scene('', 4.6, main(`${K('उदाहरण टेस्ट')}${gaugeBlock(false)}${H('हर टेस्ट के सामने एक ~range~ लिखी होती है।', 'h2')}`), { tts: 'हर टेस्ट के सामने एक रेंज लिखी होती है।' }),
    scene('', 5.6, main(`${K('उदाहरण टेस्ट')}${gaugeBlock(true)}${H('value उसके बाहर? *घबराएँ नहीं।* डॉक्टर से पूछें।', 'h2')}`), { tts: 'अगर आपकी वैल्यू उसके बाहर है, तो घबराएँ नहीं। डॉक्टर से पूछें।' }),
    scene('', 4.6, main(`<div class=row style="justify-content:center;align-items:flex-end" data-fx=pop>${avatar('mom', 'happy', 290)}${avatar('doc', 'happy', 290)}</div>${H('Rohini AI इसे ~आसान हिंदी~ में समझाता है।', 'h2')}`), { tts: 'रोहिनी ए आई इसे आसान हिंदी में समझाता है।' }),
    scene('', 4, endCard('जल्द आ रहा है', true), { tts: 'जल्द आ रहा है। वेटलिस्ट का लिंक बायो में है।', last: true }),
  ],
});

// ===== POST 7: music bed only (founder films own clip) =====
posts.push({ n: 7, slug: 'founder-story', musicOnly: 30, music: 'ambient', scenes: [] });

// ===== POST 8: second opinion (net / pink) =====
const ic = {
  rep: `<svg viewBox="0 0 100 120" width=170 height=200><rect x=10 y=8 width=80 height=104 rx=12 fill="#F4F7F6"/><rect x=10 y=8 width=80 height=26 rx=12 fill="#FF6B6B"/><path d="M26 56H74M26 72H74M26 88H56" stroke="#0B1A19" stroke-width=6 stroke-linecap=round /></svg>`,
  pill: `<svg class=spin viewBox="0 0 120 120" width=200 height=200 style="animation-duration:6s"><g transform="rotate(-40 60 60)"><rect x=10 y=36 width=100 height=48 rx=24 fill="#F4F7F6"/><path d="M60 36H86A24 24 0 0 1 86 84H60Z" fill="var(--a)"/></g></svg>`,
  q: `<svg viewBox="0 0 120 120" width=200 height=200><path d="M14 14H106V84H52L28 108V84H14Z" fill="#2EC4B6"/><text x=60 y=70 font-size=60 font-weight=800 text-anchor=middle fill="#0B1A19" font-family="Inter">?</text></svg>`,
  fam: `<div class=row style="gap:0;justify-content:center">${avatar('mom', 'happy', 220)}${avatar('you', 'happy', 220)}</div>`,
};
const item = (n, icon, t) => main(`<div class=row style="gap:40px" data-fx=pop><div class=circ style="width:170px;height:170px;font-size:96px">${n}</div><div class=float>${icon}</div></div>${H(t, 'h1')}`);
posts.push({
  n: 8, slug: 'second-opinion', music: 'uplift', scenes: [
    scene('Going for a second opinion? Bring these four things.', 4.2, T('Going for a second opinion?\nBring these *4 things.*', 'h2')),
    scene('One. All your old reports.', 3.2, item(1, ic.rep, 'All your *old reports*')),
    scene('Two. A list of your medicines.', 3.2, item(2, ic.pill, 'A list of your *medicines*')),
    scene('Three. Your questions, written down.', 3.4, item(3, ic.q, 'Your *questions* written down')),
    scene('Four. A family member.', 3.2, main(`<div data-fx=pop>${ic.fam}</div>${H('A *family member*', 'h1')}`)),
    scene('Rohini AI helps you with all four.', 4.6, main(`${H('Rohini AI helps you with *all four.*', 'h2')}${[['Reports', 'All in one place'], ['Medicines', 'Listed clearly'], ['Questions', 'Ready to ask'], ['Family', 'One summary to share']].map(a => `<div class=step data-fx=slide style="gap:28px">${YES(70)}<div class=h3>${a[0]} <span class=sub style="font-size:42px">· ${a[1]}</span></div></div>`).join('')}`)),
    scene('Launching soon. Link in bio.', 3.5, endCard('Launching soon'), { last: true }),
  ],
});

// ===== POST 9: behind the scenes (net / amber) =====
const orbit = `<div style="position:relative;width:520px;height:520px;align-self:center" data-fx=pop><div class="card" style="position:absolute;left:150px;top:150px;width:220px;height:220px;padding:0;display:flex;align-items:center;justify-content:center;border-radius:36px">${ic.rep.replace('170', '120').replace('200', '140')}</div>
 <svg class=spin viewBox="0 0 520 520" width=520 height=520 style="position:absolute;inset:0;animation-duration:9s"><circle cx=260 cy=260 r=230 fill=none stroke="rgba(244,247,246,.2)" stroke-width=3 stroke-dasharray="6 14"/>${[0, 1, 2, 3].map(i => { const ang = i * Math.PI / 2; return `<circle cx=${260 + 230 * Math.cos(ang)} cy=${260 + 230 * Math.sin(ang)} r=30 fill="${i % 2 ? '#2EC4B6' : 'var(--a)'}"/>`; }).join('')}</svg></div>`;
const finding = (t, src) => `<div class="card" data-fx=slide style="padding:32px 40px"><div class=h3 style="font-size:54px">${t}</div><div style="margin-top:16px"><span class=chip>↳ ${src}</span></div></div>`;
posts.push({
  n: 9, slug: 'behind-the-scenes', music: 'pulse', scenes: [
    scene('A peek inside Rohini AI.', 3.2, T('A peek inside *Rohini AI.*', 'h1', '', '')),
    scene('Many AI specialists review your report.', 4.6, main(`<span class=fict style="align-self:flex-start" data-fx=none>FICTIONAL EXAMPLE</span>${orbit}${H('Many *AI specialists* review your report.', 'h2')}`)),
    scene('Every point links back to the document it came from.', 5.6, main(`<span class=fict style="align-self:flex-start" data-fx=none>FICTIONAL EXAMPLE</span>${K('Your summary')}${finding('Test A is above the range', 'Lab report · page 2')}${finding('Medicine list has 3 items', 'Prescription · page 1')}${finding('Ask: when should I return?', 'Doctor note · page 3')}`)),
    scene('Every point, traceable to its source.', 4.4, main(`<span class=fict style="align-self:flex-start" data-fx=none>FICTIONAL EXAMPLE</span>${H('Every point links back to *its source*.', 'h2')}${finding('Test A is above the range', 'Lab report · page 2')}<div class=ctr style="gap:0">${ARROW}</div><div class="card row" data-fx=pop style="padding:30px 40px"><div>${ic.rep.replace('170', '110').replace('200', '130')}</div><div><div class=h3>Lab report</div><div class=sub style="font-size:36px">Page 2 · highlighted</div></div></div>`)),
    scene('Launching soon. Link in bio.', 3.5, endCard('Launching soon'), { last: true }),
  ],
});

// ===== POST 10: testers (rings / teal) =====
const people30 = `<div style="display:grid;grid-template-columns:repeat(10,1fr);gap:14px">${Array.from({ length: 30 }, (_, i) => `<div style="width:70px;height:70px;border-radius:50%;background:${i % 3 === 0 ? 'var(--a)' : '#2EC4B6'};animation:pop .4s ${0.5 + i * 0.07}s both"></div>`).join('')}</div>`;
posts.push({
  n: 10, slug: 'testers-wanted', music: 'uplift', scenes: [
    scene('We need thirty people to try Rohini AI before launch.', 5, main(`<div class=num data-count=30 data-from=0 data-delay=.3 data-dur=1.4 style="color:var(--a);font-size:300px;text-align:center">0</div>${H('people to try Rohini AI *before launch.*', 'h2')}<div data-fx=none>${people30}</div>`)),
    scene('Who? People who help a parent with medical reports.', 5, main(`${K('Who')}<div class=row style="justify-content:center" data-fx=pop>${avatar('you', 'happy', 260)}${avatar('papa', 'happy', 260)}</div>${H('People who *help a parent* with medical reports.', 'h2')}`)),
    scene('What do you do? Try the app, and tell us what is confusing.', 5, main(`${K('What you do')}<div class="ctr" data-fx=pop><svg class=float viewBox="0 0 100 100" width=240 height=240><rect x=26 y=6 width=48 height=88 rx=12 fill="none" stroke="#F4F7F6" stroke-width=5 /><path d="M40 40L60 40M40 52H60M40 64H52" stroke="#2EC4B6" stroke-width=5 stroke-linecap=round /></svg></div>${H('Try the app. Tell us *what is confusing.*', 'h2')}`)),
    scene('How? Join the waitlist, and tick test.', 5, main(`${K('How')}${H('Join the waitlist and tick *“test”*.', 'h2')}<div class="card row" style="gap:30px"><div style="width:84px;height:84px;border-radius:20px;background:#2EC4B6;display:flex;align-items:center;justify-content:center">${YES(64).replace('#2EC4B6', 'none')}</div><div class=h3>test</div></div>`)),
    scene('Join the waitlist. Tick test.', 4, endCard('Join the waitlist · tick “test”'), { last: true }),
  ],
});

// ===== POST 11: FAQ (hex / coral) =====
const qa = (q, a, yes, mood) => main(`<div class=kick>Common question</div><div class=row style="gap:30px;align-items:flex-end">${avatar('you', 'thinking', 250)}<div class="bubble" style="flex:1;font-size:54px" data-fx=none>${q}</div></div><div class=row style="gap:34px;justify-content:flex-end" data-fx=stamp>${yes ? YES(130) : NO(130)}<div class=h1 style="font-size:150px;color:${yes ? '#2EC4B6' : '#FF6B6B'}">${a}</div></div>`);
const qaS = [
  scene('Is it a doctor? No.', 3.2, qa('Is it a doctor?', 'No.', false)),
  scene('Does it diagnose? No.', 3.2, qa('Does it diagnose?', 'No.', false)),
  scene('Which languages? English and Hindi.', 3.6, main(`<div class=kick>Common question</div><div class=row style="gap:30px;align-items:flex-end">${avatar('you', 'thinking', 250)}<div class=bubble style="flex:1;font-size:54px" data-fx=none>Which languages?</div></div><div class=h1 style="font-size:120px" data-fx=stamp>~English~ &\n*हिंदी*</div>`)),
];
const freeS = scene('Is the first report free? Yes.', 3.2, qa('Is the first report free?', 'Yes.', true));
const whenS = scene('When? Soon.', 3.0, main(`<div class=kick>Common question</div><div class=row style="gap:30px;align-items:flex-end">${avatar('you', 'thinking', 250)}<div class=bubble style="flex:1;font-size:54px" data-fx=none>When does it launch?</div></div><div class=h1 style="font-size:170px;color:var(--a)" data-fx=stamp>Soon.</div>`));
const qp = f => [scene('Your questions, answered.', 3, main(`<div class=ctr data-fx=pop>${avatar('doc', 'happy', 300)}</div>${H('Your questions, *answered.*', 'h1')}`)), ...qaS, ...(f ? [freeS] : []), whenS, scene('Launching soon. Link in bio.', 3.5, endCard('Launching soon'), { last: true })];
posts.push({ n: 11, slug: 'common-questions', music: 'pulse', scenes: qp(true) });
posts.push({ n: 11, slug: 'common-questions_NO-FREE-CLAIM', music: 'pulse', scenes: qp(false) });

// ===== POST 12: thank you (confetti / amber) =====
const heart = `<svg class=pulse viewBox="0 0 100 90" width=260 height=234 style="align-self:center" data-fx=pop><path d="M50 84C20 62 6 46 6 28C6 14 17 6 29 6C38 6 46 11 50 19C54 11 62 6 71 6C83 6 94 14 94 28C94 46 80 62 50 84Z" fill="#FF6B8B"/></svg>`;
posts.push({
  n: 12, slug: 'countdown-thank-you', music: 'uplift', scenes: [
    scene('Thank you for waiting.', 3.6, main(`${heart}${H('~Thank you~ for waiting.', 'h1')}`)),
    scene(WAITLIST ? `${WAITLIST} families have joined the waitlist.` : 'To every family who joined the waitlist. You are why we build this.', 4.8, main(WAITLIST ? `<div class=num data-count=${WAITLIST} data-from=0 data-delay=.3 data-dur=1.6 style="color:var(--a);text-align:center">0</div>${H('families have joined the waitlist.', 'h2')}<div class=row style="justify-content:center" data-fx=pop>${avatar('you', 'happy', 200)}${avatar('mom', 'happy', 200)}${avatar('papa', 'happy', 200)}</div>` : `<div class=row style="justify-content:center" data-fx=pop>${avatar('you', 'happy', 220)}${avatar('mom', 'happy', 220)}${avatar('papa', 'happy', 220)}</div>${H('To every family on the waitlist: *you are why we build this.*', 'h2')}`)),
    scene('Next, testing. Then launch.', 4.6, main(`${K('What comes next')}<div class=step data-fx=slide>${YES(100)}<div class=h1 style="font-size:110px">Testing</div></div><div style="margin-left:30px" data-fx=none>${ARROW}</div><div class=step data-fx=slide><svg class=float viewBox="0 0 100 120" width=100 height=120><path d="M50 4C70 22 76 52 66 84H34C24 52 30 22 50 4Z" fill="#F4F7F6"/><circle cx=50 cy=44 r=11 fill="#2EC4B6"/><path d="M34 84L20 104L40 96ZM66 84L80 104L60 96Z" fill="var(--a)"/></svg><div class=h1 style="font-size:110px;color:var(--a)">Launch</div></div>`)),
    scene('Forward this to one person who helps a parent.', 5, main(`<div class=row style="justify-content:center" data-fx=pop>${avatar('you', 'happy', 300)}<svg class=float viewBox="0 0 100 100" width=170 height=170><path d="M10 50L90 14L64 86L48 58Z" fill="var(--a)"/></svg></div>${H('Forward this to *one person* who helps a parent.', 'h2')}`)),
    scene('Thank you. Link in bio.', 3.6, endCard('Thank you 🙏'), { last: true }),
  ],
});

// ---------- plan / render ----------
const tag = p => `post${String(p.n).padStart(2, '0')}_${p.slug}`;
const sh = (cmd, args) => new Promise((res, rej) => { const p = spawn(cmd, args, { stdio: ['ignore', 'ignore', 'pipe'] }); let e = ''; p.stderr.on('data', d => e += d); p.on('close', c => c ? rej(new Error(e.slice(-1200))) : res()); });
const planFile = path.join(OUT, 'plan.json');

function writePlan() {
  fs.mkdirSync(OUT, { recursive: true });
  const plan = {};
  posts.forEach(p => { plan[tag(p)] = { n: p.n, lang: p.lang || 'en', music: p.music, musicOnly: p.musicOnly || 0, scenes: p.scenes.map(s => ({ vo: s.vo, tts: s.tts || s.vo, min: s.min })) }; });
  fs.writeFileSync(planFile, JSON.stringify(plan, null, 1));
  console.log('plan written:', Object.keys(plan).length, 'posts');
}

const TRN = { 2: 'panel', 3: 'iris', 4: 'bars', 5: 'panel', 6: 'iris', 8: 'bars', 9: 'iris', 10: 'panel', 11: 'bars', 12: 'iris' };
const HI_CAP = {
  'रिपोर्ट में नॉर्मल रेंज क्या होती है?': 'रिपोर्ट में normal range क्या होती है?',
  'हर टेस्ट के सामने एक रेंज लिखी होती है।': 'हर टेस्ट के सामने एक range लिखी होती है।',
  'अगर आपकी वैल्यू उसके बाहर है, तो घबराएँ नहीं। डॉक्टर से पूछें।': 'अगर आपकी value उसके बाहर है, तो घबराएँ नहीं। डॉक्टर से पूछें।',
  'रोहिनी ए आई इसे आसान हिंदी में समझाता है।': 'Rohini AI इसे आसान हिंदी में समझाता है।',
  'जल्द आ रहा है। वेटलिस्ट का लिंक बायो में है।': 'जल्द आ रहा है। वेटलिस्ट का लिंक bio में है।',
};
function capPages(text, voLen, hi) {
  if (!text || !text.trim() || !voLen) return [];
  const words = text.trim().split(/\s+/), W = words.map(w => w.length + (/[.?!,।]$/.test(w) ? 3 : 0)), tot = W.reduce((a, b) => a + b, 0);
  let t = 0.45; const span = Math.max(0.5, voLen - 0.3);
  const ws = words.map((w, i) => { const t0 = t; t += span * W[i] / tot; return { w, t0, t1: t }; });
  const lim = hi ? 17 : 22, pages = []; let cur = [], len = 0;
  const flush = () => { if (cur.length) pages.push({ words: cur, t0: cur[0].t0, t1: cur[cur.length - 1].t1 + 0.2 }); cur = []; len = 0; };
  ws.forEach(w => { if (cur.length && (len + w.w.length + 1 > lim || cur.length >= 4)) flush(); cur.push(w); len += w.w.length + 1; }); flush();
  pages.forEach((pg, i) => { if (pages[i + 1]) pg.t1 = pages[i + 1].t0; });
  return pages;
}

async function renderPost(browser, p, plan) {
  const t = tag(p), pl = plan[t];
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 });
  const pg = await ctx.newPage();
  const durs = pl.scenes.map(s => Math.max(s.min, (s.voLen || 0) + 1.0));
  pl.durs = durs; const total = durs.reduce((a, b) => a + b, 0);
  const outMp4 = path.join(OUT, `${t}_silent.mp4`);
  const ff = spawn('ffmpeg', ['-y', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', outMp4], { stdio: ['pipe', 'ignore', 'pipe'] });
  let err = ''; ff.stderr.on('data', d => err += d);
  const done = new Promise((res, rej) => ff.on('close', c => c ? rej(new Error(err.slice(-800))) : res()));
  let T0 = 0; pl.starts = []; pl.reveals = [];
  for (let i = 0; i < p.scenes.length; i++) {
    const s = p.scenes[i], d = durs[i], isHi = (p.lang || 'en') === 'hi';
    await pg.setContent(page(s.h, { n: p.n, lang: p.lang || 'en' }), { waitUntil: 'load' });
    await pg.evaluate(() => prep());
    const capText = isHi ? (HI_CAP[s.tts] || s.tts) : (s.cap || s.vo);
    await pg.evaluate(pages => setCaps(pages), capPages(capText, pl.scenes[i].voLen, isHi));
    pl.reveals.push(await pg.evaluate(() => window.reveals));
    pl.starts.push(T0);
    const o = { last: !!s.last, first: i === 0, tr: TRN[p.n] || 'panel', total };
    const frames = Math.round(d * FPS);
    for (let f = 0; f < frames; f++) {
      await pg.evaluate(([a, b, c, e]) => setT(a, b, c, e), [f / FPS, T0, d, o]);
      const buf = await pg.screenshot({ type: 'jpeg', quality: 92 });
      if (i === 0 && f === Math.round(2.4 * FPS)) fs.writeFileSync(path.join(OUT, `${t}_cover.jpg`), buf);
      if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
    }
    T0 += d;
  }
  ff.stdin.end(); await done; await ctx.close();
  pl.total = T0; fs.writeFileSync(path.join(OUT, `${t}.timeline.json`), JSON.stringify(pl));
  console.log('rendered', t, T0.toFixed(1) + 's');
}

(async () => {
  const mode = process.argv[2];
  if (mode === 'plan') return writePlan();
  const plan = JSON.parse(fs.readFileSync(planFile));
  const only = process.argv.slice(3).map(Number);
  const todo = posts.filter(p => !p.musicOnly && (!only.length || only.includes(p.n)));
  const browser = await chromium.launch();
  let k = 0;
  await Promise.all(Array.from({ length: 3 }, async () => { while (k < todo.length) { const p = todo[k++]; await renderPost(browser, p, plan); } }));
  await browser.close();
})().catch(e => { console.error(e); process.exit(1); });
