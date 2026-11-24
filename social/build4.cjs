// Rohini AI v4: premium app-demo videos (3D phone, floating UI, keyword beats), posts 13-23.
//   node build4.cjs render [post numbers]   -> out4/postNN_*_silent.mp4 + timeline json (events for audio)
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), { spawn } = require('child_process');
const OUT = path.join(__dirname, 'out4'); fs.mkdirSync(OUT, { recursive: true });
const BRAND = '/home/user/sevoai/design/brand';
const b64 = f => fs.readFileSync(f).toString('base64');
const LOGO = 'data:image/svg+xml;base64,' + b64(`${BRAND}/rohini-logo-dark.svg`);
const FPS = 30, INTRO = 1.9, TAIL = 1.0, HANDLE = '@ai.rohinicorp';

// ---------- constellation icon ----------
const LN = [[250, 184, 525, 184], [199, 240, 199, 436], [240, 225, 392, 370], [545, 235, 466, 360], [470, 452, 565, 570]], ND = [[200, 185], [576, 185], [435, 408], [200, 495], [602, 616]];
const icon = (size, am = '#FDB93B') => `<svg viewBox="110 110 580 580" width=${size} height=${size}>${LN.map(l => `<line x1=${l[0]} y1=${l[1]} x2=${l[2]} y2=${l[3]} stroke="#F7FAF9" stroke-width=22 stroke-linecap=round />`).join('')}${ND.map(n => `<circle cx=${n[0]} cy=${n[1]} r=46 fill="${am}"/>`).join('')}</svg>`;

// ---------- small icons for pills (24x24, stroke) ----------
const IC = {
  trend: '<path d="M3 17l6-6 4 4 8-9"/><circle cx="9" cy="11" r="1.4"/><circle cx="13" cy="15" r="1.4"/>',
  check: '<circle cx="12" cy="12" r="9"/><path d="M8 12.5l3 3 5-6"/>',
  bulb: '<path d="M9 18h6M10 21h4M12 3a6 6 0 0 0-3.5 10.9c.6.5 1 1.2 1 2.1h5c0-.9.4-1.6 1-2.1A6 6 0 0 0 12 3z"/>',
  ask: '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.5a2.5 2.5 0 1 1 3.5 2.3c-.7.4-1 1-1 1.7M12 17h.01"/>',
  chat: '<path d="M4 5h16v11H9l-5 4z"/>',
  family: '<circle cx="8" cy="8" r="3"/><circle cx="17" cy="9" r="2.5"/><path d="M2.5 20c0-3.5 2.5-6 5.5-6s5.5 2.5 5.5 6M14 19c.2-2.5 1.8-4.2 4-4.2s3.5 1.7 3.5 4.2"/>',
  shield: '<path d="M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z"/><path d="M9 12l2.2 2.2L15.5 10"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c3 3 3 15 0 18M12 3c-3 3-3 15 0 18"/>',
  upload: '<path d="M12 16V4M7 9l5-5 5 5M4 20h16"/>',
  warn: '<path d="M12 3l10 18H2z"/><path d="M12 10v5M12 18h.01"/>',
  doc: '<path d="M6 3h9l4 4v14H6z"/><path d="M9 12h7M9 16h7"/>',
  lock: '<rect x="5" y="11" width="14" height="10" rx="2"/><path d="M8 11V8a4 4 0 0 1 8 0v3"/>',
  heart: '<path d="M12 20S4 14.5 4 9a4 4 0 0 1 8-1 4 4 0 0 1 8 1c0 5.500-8 11-8 11z"/>',
  star: '<path d="M12 3l2.7 5.600 6.100.9-4.400 4.300 1 6.100L12 17l-5.400 2.900 1-6.100L3.200 9.500l6.100-.9z"/>',
  list: '<path d="M8 6h12M8 12h12M8 18h12M4 6h.01M4 12h.01M4 18h.01"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  cam: '<path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.500"/>',
};
const ico = (k, s = 34) => `<svg viewBox="0 0 24 24" width=${s} height=${s} fill=none stroke="#F2B84B" stroke-width=1.8 stroke-linecap=round stroke-linejoin=round>${IC[k]}</svg>`;

// ---------- css ----------
const CSS = `
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1920px;overflow:hidden}
body{background:#082826;font-family:Inter,FreeSans,'Noto Color Emoji',sans-serif;color:#F4F7F6;position:relative}
.bg0{position:absolute;inset:0;background:linear-gradient(180deg,#0E4D49 0%,#0A3835 38%,#071F1E 100%)}
.bg0:after{content:'';position:absolute;inset:0;background:radial-gradient(ellipse 80% 40% at 30% 20%,rgba(46,196,182,.28),transparent),radial-gradient(ellipse 70% 35% at 80% 75%,rgba(242,184,75,.16),transparent)}
.wave{position:absolute;left:0;width:2160px;height:700px}
.streak{position:absolute;height:2px;width:1600px;background:linear-gradient(90deg,transparent,rgba(180,255,240,.18),transparent);transform:rotate(-24deg);transform-origin:0 0}
.bk{position:absolute;border-radius:50%}
.stage{position:absolute;inset:0;perspective:2300px;perspective-origin:50% 42%;transform-style:preserve-3d}
.abs{position:absolute;left:0;top:0;will-change:transform,opacity,filter}
#ph{left:280px;top:372px;width:520px;height:1040px;transform-style:preserve-3d}
.bezel{position:absolute;inset:0;border-radius:64px;background:linear-gradient(145deg,#26403c,#0b1513 55%,#16302c);box-shadow:0 0 0 2px rgba(255,255,255,.16) inset,0 60px 140px rgba(0,0,0,.55),0 0 160px rgba(46,196,182,.22)}
.screen{position:absolute;inset:14px;border-radius:50px;overflow:hidden;background:linear-gradient(180deg,#111d1b,#091211)}
.gloss{position:absolute;inset:0;border-radius:64px;background:linear-gradient(115deg,rgba(255,255,255,.17) 0%,transparent 22%,transparent 70%,rgba(255,255,255,.06) 100%);pointer-events:none}
.scr{position:absolute;inset:0;opacity:0}
/* app ui */
.sb{height:46px;display:flex;justify-content:space-between;align-items:center;padding:6px 34px 0;font-size:15px;font-weight:700}
.hdr{display:flex;align-items:center;gap:12px;padding:8px 24px 14px;font-size:20px;font-weight:700}.hdr small{display:block;font-size:13px;font-weight:500;color:#8aa09c}
.pad{padding:0 22px}
.serif{font-family:'Liberation Serif',FreeSerif,serif;font-weight:400}
.greet{font-size:46px;line-height:1.08;text-align:center;margin:26px 0 8px}
.q2{font-size:16px;color:#9db1ad;text-align:center;margin-bottom:22px}
.c2{background:rgba(255,255,255,.055);border:1px solid rgba(255,255,255,.11);border-radius:22px;padding:18px}
.hint{font-size:16px;color:#9db1ad;line-height:1.4;min-height:66px}
.hint .typed{color:#eaf3f1}
.row2{display:flex;align-items:center;gap:10px;margin-top:14px}
.chip2{padding:8px 14px;border-radius:99px;border:1px solid rgba(255,255,255,.2);font-size:15px;color:#d5e3e0;white-space:nowrap}
.send{margin-left:auto;background:#2EC4B6;color:#04211e;border-radius:99px;padding:10px 24px;font-weight:800;font-size:16px}
.sugg{margin-top:12px;padding:15px 18px;border-radius:18px;background:rgba(255,255,255,.05);border:1px solid rgba(255,255,255,.1);font-size:17px}
.cred{text-align:center;font-size:14px;color:#8aa09c;margin-top:24px}.cred b{color:#2EC4B6}
.ban{background:linear-gradient(90deg,#4a2420,#2c1816);border:1px solid #8b4a43;border-radius:16px;padding:14px 16px;font-size:15px;line-height:1.4;color:#f3d6d1}.ban b{color:#ffa89c}
.sumtxt{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.1);border-radius:16px;padding:14px 16px;font-size:16px;line-height:1.4;margin-top:12px}
.frow{display:flex;gap:10px;align-items:flex-start;background:rgba(255,255,255,.055);border:1px solid rgba(255,255,255,.1);border-radius:16px;padding:12px 14px;margin-top:10px;font-size:15px;line-height:1.35}
.frow .lk{margin-left:auto;font-size:13px;color:#2EC4B6;font-weight:700;white-space:nowrap}
.tag{flex:none;padding:4px 10px;border-radius:9px;font-size:13px;font-weight:800;letter-spacing:.02em}
.tag.fact{background:#143f3b;color:#5fe3d3;border:1px solid #2EC4B6}.tag.unc{background:#4a3a14;color:#ffd27a;border:1px solid #d9a441}.tag.mis{background:#4a2a24;color:#ffb3a3;border:1px solid #d9755f}
.qc{background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);border-radius:18px;padding:16px;margin-top:12px}
.qc h4{font-size:17px;margin-bottom:8px}.qc li{font-size:15px;color:#c3d3cf;margin:6px 0 6px 18px;line-height:1.35}
.acts{display:flex;gap:10px;margin-top:12px}.acts span{padding:7px 14px;border-radius:99px;border:1px solid rgba(255,255,255,.2);font-size:14px}
.bu{background:#1b3a36;border-radius:18px 18px 4px 18px;padding:12px 14px;font-size:15px;margin:10px 0 10px 70px;line-height:1.35}
.ba{background:rgba(255,255,255,.07);border-radius:18px 18px 18px 4px;padding:12px 14px;font-size:15px;margin:10px 40px 10px 0;line-height:1.4}
.fcard{display:flex;align-items:center;gap:14px;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.12);border-radius:18px;padding:14px;margin-top:12px}
.fi{width:46px;height:56px;border-radius:9px;background:#f4f7f6;color:#0b1a19;font-size:12px;font-weight:800;display:flex;align-items:flex-end;justify-content:center;padding-bottom:6px;position:relative;overflow:hidden}.fi:before{content:'';position:absolute;top:0;left:0;right:0;height:18px;background:var(--ft,#ff6b6b)}
.fn{font-size:16px;font-weight:700}.fs{font-size:13px;color:#8aa09c}
.ok{margin-left:auto;width:28px;height:28px;border-radius:50%;background:#2EC4B6}
.drop{border:2px dashed rgba(46,196,182,.5);border-radius:22px;padding:22px;text-align:center;font-size:16px;color:#bfd3cf;background:rgba(46,196,182,.06)}
.big{background:#2EC4B6;color:#04211e;border-radius:18px;padding:16px;text-align:center;font-weight:800;font-size:18px;margin-top:18px}
.prow{display:flex;align-items:center;gap:14px;padding:14px 16px;border-radius:18px;background:rgba(255,255,255,.055);border:1px solid rgba(255,255,255,.1);margin-top:12px;font-size:18px;font-weight:600}
.av2{width:44px;height:44px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-weight:800;color:#06201d}
.tog{display:flex;background:rgba(255,255,255,.08);border-radius:99px;padding:4px;margin:6px auto 14px;width:260px}.tog span{flex:1;text-align:center;padding:9px;border-radius:99px;font-size:16px;font-weight:700}.tog .on{background:#2EC4B6;color:#04211e}
.cb{display:flex;gap:12px;align-items:flex-start;font-size:15px;line-height:1.4;margin-top:16px;color:#d5e3e0}.cb i{flex:none;width:26px;height:26px;border-radius:7px;border:2px solid #2EC4B6;display:flex;align-items:center;justify-content:center}
.lockb{display:flex;align-items:center;gap:10px;padding:12px 14px;border-radius:16px;background:rgba(46,196,182,.1);border:1px solid rgba(46,196,182,.4);font-size:15px;color:#bff3ec;margin-top:14px}
.cs{font-size:13px;letter-spacing:.14em;text-transform:uppercase;color:#7d938f;margin:16px 0 4px;font-weight:700}
.crow{padding:14px 16px;border-radius:14px;font-size:17px;margin-top:6px;background:rgba(255,255,255,.04)}
.spchip{position:absolute;padding:7px 14px;border-radius:99px;background:rgba(10,20,18,.9);border:1px solid rgba(255,255,255,.18);font-size:14px;font-weight:600;white-space:nowrap}.spchip:before{content:'';display:inline-block;width:8px;height:8px;border-radius:50%;background:#F2B84B;margin-right:8px}
.fr{background:rgba(18,30,28,.94);border:1px solid rgba(255,255,255,.15);border-radius:20px;padding:14px 18px;font-size:20px;line-height:1.35;width:360px;box-shadow:0 20px 50px rgba(0,0,0,.4)}
.fr.red{background:linear-gradient(90deg,#4f2722,#2e1a17);border-color:#94504a;color:#f6d9d4}.fr.red b{color:#ffab9d}
.fr.lab{width:auto;border-radius:99px;padding:10px 20px;font-size:21px;font-weight:600;color:#d7e6e3}
.tap{position:absolute;width:70px;height:70px;margin:-35px 0 0 -35px;border-radius:50%;border:3px solid rgba(255,255,255,.9);background:rgba(46,196,182,.35);opacity:0;animation:tap .9s ease-out both}
/* typography */
.top{position:absolute;left:56px;right:56px;top:92px;text-align:center;font-size:62px;line-height:1.14;font-weight:700;letter-spacing:-.01em;text-shadow:0 6px 30px rgba(0,0,0,.35)}
.tw{display:inline-block;margin:0 .13em;animation:twin .6s cubic-bezier(.16,1,.3,1) both}
.tw.t{color:#2EC4B6}.tw.a{color:#F2B84B}
.key{position:absolute;left:30px;right:30px;text-align:center;font-weight:800;letter-spacing:-.03em;line-height:1;white-space:nowrap;text-shadow:0 10px 50px rgba(0,0,0,.4)}
.pw{position:absolute;left:0;right:0;top:1470px;display:flex;justify-content:center}
.pillx{position:relative;display:flex;align-items:center;gap:18px;padding:0 44px 0 30px;height:96px;border-radius:99px;background:linear-gradient(180deg,rgba(40,52,40,.92),rgba(18,26,22,.94));border:3px solid rgba(242,184,75,.75);box-shadow:0 0 50px rgba(242,184,75,.28),inset 0 0 30px rgba(242,184,75,.08);font-size:40px;font-weight:700;white-space:nowrap}
.disc{position:absolute;left:0;right:0;bottom:44px;text-align:center;font-size:23px;letter-spacing:.05em;color:rgba(244,247,246,.5);font-weight:500}
.vig{position:absolute;inset:0;background:radial-gradient(ellipse at 50% 46%,transparent 55%,rgba(0,0,0,.5) 100%);pointer-events:none}
/* outro */
.olg{position:absolute;left:100px;top:380px;width:880px}
.opill{position:absolute;left:90px;right:90px;height:92px;border-radius:99px;display:flex;align-items:center;gap:22px;padding:0 36px;background:linear-gradient(180deg,rgba(40,52,40,.9),rgba(18,26,22,.92));border:3px solid rgba(242,184,75,.7);box-shadow:0 0 44px rgba(242,184,75,.22);font-size:38px;font-weight:700}
.soon{position:absolute;left:0;right:0;text-align:center;font-weight:800;font-size:128px;letter-spacing:-.03em}
.sub2{position:absolute;left:0;right:0;text-align:center;font-weight:600;font-size:44px;color:#F2B84B}
.foot{position:absolute;left:60px;right:60px;text-align:center;font-size:27px;line-height:1.4;color:rgba(244,247,246,.6)}
@keyframes twin{from{opacity:0;filter:blur(16px);transform:translateY(22px)}to{opacity:1;filter:blur(0);transform:none}}
@keyframes tap{0%{opacity:0;transform:scale(.4)}25%{opacity:1}100%{opacity:0;transform:scale(1.8)}}
@keyframes rise{from{opacity:0;transform:translateY(34px) scale(.97)}to{opacity:1;transform:none}}
@keyframes popin{0%{opacity:0;transform:scale(.7)}70%{transform:scale(1.04)}100%{opacity:1;transform:scale(1)}}
@keyframes slidein{from{opacity:0;transform:translateX(60px)}to{opacity:1;transform:none}}
@keyframes hl{0%,100%{box-shadow:0 0 0 0 rgba(242,184,75,0)}30%,70%{box-shadow:0 0 0 3px rgba(242,184,75,.95),0 0 36px rgba(242,184,75,.5)}}
@keyframes grow{from{width:0}to{width:100%}}
@keyframes bokeh{0%,100%{transform:translateY(0);opacity:.15}50%{transform:translateY(-90px);opacity:.75}}
@keyframes wav{from{transform:translateX(0)}to{transform:translateX(-1080px)}}
@keyframes orbit{to{transform:rotate(360deg)}}
@keyframes pulse2{0%,100%{transform:scale(1)}50%{transform:scale(1.12)}}
@keyframes dashd{to{stroke-dashoffset:0}}
`;

// ---------- helpers ----------
const rng = seed => { let s = seed * 9301 + 49297; return () => (s = (s * 9301 + 49297) % 233280) / 233280; };
const fmtw = w => w.replace(/\*(.+?)\*/g, '<span class=t>$1</span>').replace(/~(.+?)~/g, '<span class=a>$1</span>');
const K = o => `data-k='${JSON.stringify(o)}'`;
const r2 = x => Math.round(x * 100) / 100;

function background(n) {
  const r = rng(n * 5 + 1); let h = `<div class=bg0></div>`;
  const wav = (y, a, c, d, ph) => { let p = `M0 ${y}`; for (let x = 0; x <= 2160; x += 24) p += `L${x} ${(y + Math.sin(x / 1080 * Math.PI * 2 + ph) * a + Math.sin(x / 270 + ph) * a * .25).toFixed(1)}`; p += 'L2160 1000L0 1000Z'; return `<svg class="wave" style="top:${y - 40}px;animation:wav ${d}s linear infinite" viewBox="0 ${y - 40} 2160 700" preserveAspectRatio="none"><path d="${p}" fill="${c}"/></svg>`; };
  h += wav(1040, 70, 'rgba(10,70,66,.45)', 46, n) + wav(1300, 90, 'rgba(8,52,50,.6)', 38, n + 2) + wav(1560, 70, 'rgba(6,36,35,.75)', 30, n + 4);
  h += Array.from({ length: 6 }, (_, i) => `<div class=streak style="left:${-200 + r() * 900}px;top:${200 + r() * 1300}px;opacity:${.4 + r() * .5}"></div>`).join('');
  h += Array.from({ length: 34 }, (_, i) => { const s = 8 + r() * 40, c = i % 3 === 0 ? '242,184,75' : '120,235,220'; return `<div class=bk style="left:${r() * 1040}px;top:${r() * 1880}px;width:${s}px;height:${s}px;background:radial-gradient(circle,rgba(${c},${.35 + r() * .4}),rgba(${c},0) 70%);filter:blur(${r() > .6 ? 3 : 0.5}px);animation:bokeh ${7 + r() * 9}s ease-in-out infinite;animation-delay:-${(r() * 12).toFixed(1)}s"></div>`; }).join('');
  return h;
}

// ---------- UI screens (builders receive ctx) ----------
const sbar = `<div class=sb><span>9:41</span><span>●●● ▮</span></div>`;
const hdr = (t = 'Rohini AI', sub = '') => `${sbar}<div class=hdr>${icon(30)}<div>${t}${sub ? `<small>${sub}</small>` : ''}</div></div>`;
const typed = (ctx, i, off, text, cps = 20) => `<span class=typed data-type="${text}" data-t0="${r2(ctx.B[i] + off)}" data-cps="${cps}"></span>`;
const tapE = (ctx, i, off, x, y) => { ctx.ev('tap', ctx.B[i] + off); return `<div class=tap style="left:${x}px;top:${y}px;animation-delay:${r2(ctx.B[i] + off)}s"></div>`; };
const anim = (ctx, i, off, name = 'rise', dur = .55) => `animation:${name} ${dur}s ${r2(ctx.B[i] + off)}s both`;
const hlA = (ctx, i, off) => `animation:hl 1.5s ${r2(ctx.B[i] + off)}s both`;

const S = {
  home: (ctx, o = {}) => `${hdr()}<div class=pad><div class="greet serif">Good evening,<br>Riya</div><div class=q2>What would you like to understand today?</div>
   <div class=c2><div class=hint>${o.type ? typed(ctx, o.type[0], o.type[1], o.type[2], 18) : 'Describe the problem in your own words. Hindi or English is fine.'}</div><div class=row2><span class=chip2 style="${o.attach != null ? hlA(ctx, o.attach, .1) : ''}">＋ Attach reports</span><span class=chip2>For: Me</span><span class=send>Send</span></div></div>
   ${['Explain my blood report', 'Help me read a prescription', 'Questions before surgery'].map((s, k) => `<div class=sugg style="${o.sugg && o.sugg[k] != null ? hlA(ctx, o.sugg[k], .15) : ''}">${s}</div>`).join('')}
   <div class=cred><b>1 free report</b> · Add</div></div>${o.tap ? tapE(ctx, o.tap[0], o.tap[1], o.tap[2], o.tap[3]) : ''}`,
  upload: (ctx, i) => `${hdr('New case', 'For: Me')}<div class=pad><div class=drop style="${anim(ctx, i, .1)}">Add prescriptions, lab reports and scan reports<br><small style="color:#8aa09c">PDF or photo</small></div>
   ${[['Lab_report.pdf', 'PDF · 2 pages', '#ff6b6b'], ['Prescription.jpg', 'Photo', '#F2B84B'], ['Scan_report.pdf', 'PDF · 1 page', '#ff6b6b'], ['Blood_test.jpg', 'Photo', '#F2B84B']].map((f, k) => `<div class=fcard style="${anim(ctx, i, .45 + k * .45, 'slidein')}"><div class=fi style="--ft:${f[2]}">${f[1].startsWith('P') && f[1].includes('Photo') ? 'JPG' : 'PDF'}</div><div><div class=fn>${f[0]}</div><div class=fs>${f[1]}</div></div><div class=ok style="${anim(ctx, i, .75 + k * .45, 'popin', .35)}"></div></div>`).join('')}
   <div class=big style="${anim(ctx, i, 2.4, 'popin')}">Read my reports</div></div>`,
  special: (ctx, i) => `${hdr('Fever and cough', 'For: Me')}<div class=pad><div class="c2" style="margin-top:8px;height:330px;position:relative;overflow:hidden">
   <svg viewBox="0 0 440 240" width=440 height=240 style="position:absolute;left:0;top:0"><g style="transform-origin:220px 120px;animation:orbit 30s linear infinite"><circle cx=220 cy=120 r=96 fill=none stroke="rgba(255,255,255,.12)" stroke-dasharray="4 9"/></g>
    <polyline points="40,170 120,120 200,150 290,70 380,100" fill=none stroke="#F2B84B" stroke-width=3 stroke-dasharray=600 stroke-dashoffset=600 style="animation:dashd 2.4s ${r2(ctx.B[i])}s ease-out forwards"/>${[[40, 170], [120, 120], [200, 150], [290, 70], [380, 100]].map((p, k) => `<circle cx=${p[0]} cy=${p[1]} r=${k === 3 ? 9 : 6} fill="${k === 3 ? '#F2B84B' : '#2EC4B6'}" style="animation:popin .4s ${r2(ctx.B[i] + .3 + k * .35)}s both"/>`).join('')}</svg>
   ${['Radiology', 'Haematology', 'Medicine', 'Pulmonology', 'Cardiology'].map((s, k) => `<div class=spchip style="left:${[18, 24, 270, 300, 150][k]}px;top:${[40, 150, 36, 150, 232][k]}px;${anim(ctx, i, .5 + k * .5, 'popin', .4)}">${s}</div>`).join('')}
   <div class="serif" style="position:absolute;left:0;right:0;bottom:30px;text-align:center;font-size:25px">Your summary is taking shape</div><div style="position:absolute;left:0;right:0;bottom:8px;text-align:center;font-size:13px;color:#8aa09c">About 2 minutes · You can close this page</div></div>
   <div class="c2" style="margin-top:14px;background:rgba(242,184,75,.08);border-color:rgba(242,184,75,.35);font-size:15px;line-height:1.4"><b>While you wait</b><br>Note the highest fever reading and when it began. Your doctor will ask.</div></div>`,
  report: (ctx, o = {}) => { const f = o.focus || {}; const hlr = k => f[k] != null ? hlA(ctx, f[k], .2) : ''; return `${hdr('Fever and cough', 'For: Me')}<div class=pad>
   <div class=ban style="${hlr('ban')}"><b>See a doctor today</b> if the fever is above 103°F or breathing gets hard. Emergency: call <b>112</b> or <b>108</b>.</div>
   <div class=sumtxt>Your blood count shows a raised white cell count. The cough has lasted 2 weeks despite antibiotics.</div>
   <div class=frow style="${hlr('fact')}"><span class="tag fact">Fact</span><span>WBC 13,800/µL, above the lab's range of 4,000–11,000</span><span class=lk>Evidence</span></div>
   <div class=frow style="${hlr('unc')}"><span class="tag unc">Uncertain</span><span>Whether this is still an infection or something else</span><span class=lk>Evidence</span></div>
   <div class=frow style="${hlr('mis')}"><span class="tag mis">Missing</span><span>A chest X-ray, which doctors often ask for here</span><span class=lk>Why</span></div>
   <div class=qc style="${hlr('q')}"><h4>Questions to ask your doctor</h4><ol><li>Do I need a chest X-ray or a sputum test now?</li><li>Should the antibiotic be changed?</li></ol><div class=acts><span>Copy</span><span>WhatsApp</span><span>Save PDF</span></div></div></div>`; },
  qs: (ctx, i, o = {}) => `${hdr('Fever and cough', 'For: Me')}<div class=pad><div class="qc" style="margin-top:6px"><h4>Questions to ask your doctor</h4><ol>${['Do I need a chest X-ray or a sputum test now?', 'Should the antibiotic be changed?', 'What warning signs should I watch for at home?', 'When should I come back for a review?'].map((q, k) => `<li style="${anim(ctx, i, .3 + k * .5, 'slidein')}">${q}</li>`).join('')}</ol>
   <div class=acts style="${anim(ctx, i, 2.6)}"><span style="${o.copy != null ? hlA(ctx, o.copy, .2) : ''}">Copy</span><span style="${o.wa != null ? hlA(ctx, o.wa, .2) : ''}">WhatsApp</span><span>Save PDF</span></div></div>
   ${o.wa != null ? `<div class=bu style="margin-top:18px;${anim(ctx, o.wa, .5, 'slidein')}">Questions for my doctor — shared from Rohini AI</div>` : ''}</div>${o.wa != null ? tapE(ctx, o.wa, .25, 270, 505) : ''}`,
  family: (ctx, i) => `${hdr('Family', 'People you care for')}<div class=pad>${[['R', 'Riya', 'You', '#2EC4B6'], ['P', 'Papa', 'Father', '#F2B84B'], ['M', 'Maa', 'Mother', '#ff8fa3']].map((p, k) => `<div class=prow style="${anim(ctx, i, .3 + k * .6, 'slidein')}"><div class=av2 style="background:${p[3]}">${p[0]}</div><div>${p[1]}<small style="display:block;font-size:13px;color:#8aa09c;font-weight:500">${p[2]}</small></div></div>`).join('')}
   <div class=prow style="border-style:dashed;color:#2EC4B6;${anim(ctx, i, 2.2, 'popin')}">＋ Add a person</div></div>`,
  addp: (ctx, i) => `${hdr('Add a person')}<div class=pad><div class=c2 style="margin-top:6px"><div class=fs>Name</div><div style="font-size:20px;font-weight:700;margin:4px 0 14px">${typed(ctx, i, .3, 'Papa', 8)}</div><div class=fs>Relation</div><div style="font-size:18px;margin:4px 0 14px">Father</div><div class=fs>Age</div><div style="font-size:18px;margin:4px 0 4px">68</div></div>
   <div class=cb style="${anim(ctx, i, 1.3)}"><i style="${anim(ctx, i, 2.6, 'popin', .3)}"><svg viewBox="0 0 24 24" width=18 height=18 fill=none stroke="#2EC4B6" stroke-width=3 stroke-linecap=round><path d="M5 12.500l4.500 4.500L19 7"/></svg></i><span>I have this person's permission to share their health information.</span></div><div class=big style="${anim(ctx, i, 3.2, 'popin')}">Add Papa</div></div>${tapE(ctx, i, 2.55, 46, 612)}`,
  cases: (ctx, i) => `${hdr('Your cases')}<div class=pad><div class=lockb style="${anim(ctx, i, .2)}"><svg viewBox="0 0 24 24" width=24 height=24 fill=none stroke="#2EC4B6" stroke-width=2 stroke-linecap=round>${IC.lock}</svg>Only you can see these cases</div>
   <div class=cs>Today</div><div class=crow style="${anim(ctx, i, .6, 'slidein')}">Fever and cough · Me</div><div class=crow style="${anim(ctx, i, 1.0, 'slidein')}">Thyroid report · Maa</div><div class=cs>Earlier</div><div class=crow style="${anim(ctx, i, 1.4, 'slidein')}">Knee MRI · Papa</div>
   <div class=lockb style="margin-top:26px;${anim(ctx, i, 2.2)}"><svg viewBox="0 0 24 24" width=24 height=24 fill=none stroke="#2EC4B6" stroke-width=2 stroke-linecap=round>${IC.shield}</svg>Names of family members are never sent to the AI</div></div>`,
  lang: (ctx, i) => `${hdr('Fever and cough', 'For: Me')}<div class=pad><div class=tog><span>English</span><span class=on>हिंदी</span></div>
   <div class=sumtxt style="font-size:17px;line-height:1.6">आपकी खून की जाँच में सफ़ेद रक्त कोशिकाएँ सामान्य से ज़्यादा हैं। खाँसी दवा लेने के बाद भी 2 हफ़्ते से है।</div>
   <div class=qc><h4>डॉक्टर से पूछने के सवाल</h4><ol><li>क्या अभी छाती का एक्स-रे कराना चाहिए?</li><li>क्या एंटीबायोटिक बदलनी चाहिए?</li></ol></div></div>`,
  chat: (ctx, i) => `${hdr('Fever and cough', 'For: Me')}<div class=pad><div class=bu style="${anim(ctx, i, .3, 'slidein')}">Kya mujhe Azithromycin band kar dena chahiye?</div><div class=ba style="${anim(ctx, i, 1.2)}">Dawai band karne ya badalne ka faisla sirf aapke doctor le sakte hain. Aapki prescription mein Azithromycin 500 mg, 5 din ke liye likhi hai.</div><div class=ba style="${anim(ctx, i, 2.0)}">Doctor se ye poochhiye: “Bukhar 2 hafte se hai. Kya dawai badalni chahiye, ya pehle X-ray karwana chahiye?”</div></div>`,
};

// ---------- floating fragments ----------
const FR = {
  banner: `<div class="fr red"><b>See a doctor today</b> if the fever is above 103°F or breathing gets hard. Emergency: call 112 or 108.</div>`,
  fact: `<div class=fr><span class="tag fact">Fact</span>&nbsp; WBC 13,800/µL, above the lab's range</div>`,
  unc: `<div class=fr><span class="tag unc">Uncertain</span>&nbsp; Whether this is still an infection</div>`,
  mis: `<div class=fr><span class="tag mis">Missing</span>&nbsp; A chest X-ray, often asked for here</div>`,
  q: `<div class=fr><b>Questions to ask your doctor</b><br><span style="color:#b9cbc7;font-size:17px">1. Do I need a chest X-ray now?</span></div>`,
  wait: `<div class=fr style="background:#3a2f18;border-color:#7d6431"><b>While you wait</b><br><span style="font-size:17px">Note the highest fever reading.</span></div>`,
  lab: t => `<div class="fr lab">${t}</div>`,
  file: (n, c) => `<div class="fr lab" style="display:flex;gap:12px;align-items:center"><div class=fi style="--ft:${c};width:34px;height:42px;font-size:10px">PDF</div>${n}</div>`,
  person: (n, c) => `<div class="fr lab" style="display:flex;gap:12px;align-items:center"><div class=av2 style="background:${c};width:36px;height:36px;font-size:17px">${n[0]}</div>${n}</div>`,
};
const SLOTS = [[-50, 470, -60, -10], [690, 400, 140, 9], [10, 760, 40, 6], [700, 700, -80, -7], [-30, 1010, 90, -5], [690, 960, 20, 8], [30, 1230, -40, 7], [720, 1190, 110, -9]];

// ---------- timeline builder ----------
function build(n, spec) {
  const vf = path.join(__dirname, 'vo4', `p${n}.json`);
  let vo; if (fs.existsSync(vf)) vo = JSON.parse(fs.readFileSync(vf)); else { // layout preview only (no voiceover yet)
    const bt = JSON.parse(fs.readFileSync(path.join(__dirname, 'vo4', 'scripts4.json')))[String(n)], tot = bt.reduce((a, b) => a + b.length, 0); let c = 0; vo = { dur: 24, est: true, segs: bt.map(b => { const a = 24 * c / tot; c += b.length; return [r2(a + (a ? .4 : 0)), r2(24 * c / tot - .3)]; }) }; }
  const N = spec.beats.length; if (vo.segs.length !== N) throw new Error(`post ${n}: ${vo.segs.length} segments vs ${N} beats`);
  const B = vo.segs.map((s, i) => r2(INTRO + s[0] - (i === 0 ? 0.05 : 0.14))), total = r2(INTRO + vo.dur + TAIL);
  const E = B.map((b, i) => (i < N - 1 ? B[i + 1] : total));
  const EV = []; const ev = (type, t, g = 1) => EV.push({ type, t: r2(t), g });
  const ctx = { B, E, ev };
  let html = '', els = '';
  // intro icon
  html += `<div class="abs" style="left:380px;top:760px;width:320px;height:320px" ${K([{ t: 0, s: .5, o: 0, b: 12 }, { t: .55, s: 1, o: 1, b: 0, e: 'out' }, { t: INTRO - .7, s: 1, o: 1 }, { t: INTRO + .15, s: 5, o: 0, b: 16 }])}>
    <div style="position:absolute;inset:0;border-radius:84px;background:linear-gradient(145deg,rgba(255,255,255,.18),rgba(255,255,255,.04));border:2px solid rgba(255,255,255,.22);box-shadow:0 0 90px rgba(46,196,182,.4)"></div>
    <div style="position:absolute;inset:34px;border-radius:60px;background:linear-gradient(145deg,#173a35,#0a1816);border:2px solid rgba(255,255,255,.18)"></div>
    <div style="position:absolute;left:100px;top:100px;width:120px;height:120px;border-radius:30px;background:#0a1513;border:2px solid rgba(255,255,255,.15);display:flex;align-items:center;justify-content:center">${icon(76)}</div></div>`;
  ev('sweep', INTRO - .75); ev('hit', .5, .9);
  // phone + screens
  const poses = { flat: { y: 0, s: 1 }, hero: { rx: 16, ry: -30, rz: -6, s: .93, x: -20 }, left: { rx: 9, ry: -24, rz: -3, s: .97 }, right: { rx: 9, ry: 24, rz: 3, s: .97 }, float: { rx: 14, ry: 18, rz: -9, s: .94, y: -10 }, close: { s: 1.1, y: -30 }, low: { rx: 20, ry: -12, rz: 4, s: .9, y: 30 }, back: { rx: -8, ry: 20, rz: 5, s: .95 }, spin: { rx: 6, ry: -38, rz: 2, s: .92 } };
  const P = (name, extra = {}) => ({ x: 0, y: 0, z: 0, rx: 0, ry: 0, rz: 0, s: 1, o: 1, b: 0, ...(poses[name] || poses.flat), ...extra });
  const pk = [{ t: 0, ...P('hero', { o: 0, s: .5, z: -500, b: 10 }) }, { t: INTRO - .7, ...P('hero', { o: 0, s: .5, z: -500, b: 10 }) }];
  let prev = P('hero', { o: 1 }); pk.push({ t: INTRO + .55, ...prev, e: 'out' });
  spec.beats.forEach((b, i) => { if (i === N - 1) return; const pose = P(b.pose || 'flat'); if (i > 0) { pk.push({ t: B[i], ...prev }); pk.push({ t: B[i] + 1.0, ...pose, e: 'out' }); ev('whoosh', B[i] - .05, .8); prev = pose; } });
  pk.push({ t: B[N - 1] - .1, ...prev }); pk.push({ t: B[N - 1] + .6, ...P('low', { y: 500, s: .6, o: 0, b: 12 }), e: 'out' });
  const scr = spec.screens.map(sc => { const a = B[sc.from], b = E[sc.to]; return `<div class=scr ${K([{ t: a - .05, o: 0 }, { t: a + .4, o: 1, e: 'out' }, { t: b - .05, o: 1 }, { t: b + .4, o: 0 }])}>${sc.html(ctx)}</div>`; }).join('');
  const ph = `<div class="abs" id=ph ${K(pk)}><div class=bezel></div><div class=screen>${scr}</div><div class=gloss></div></div>`;
  // intro + beat fragments
  let frs = '';
  (spec.intro || []).slice(0, 8).forEach((h, i) => { const s = SLOTS[i], tin = INTRO + .1 + i * .08, tout = B[2] + .3 + i * .1; frs += `<div class=abs ${K([{ t: tin - .01, x: s[0] + (s[0] < 300 ? -300 : 300), y: s[1] + 80, z: s[2] - 900, rz: s[3] + 14, o: 0, b: 16 }, { t: tin + 1.2, x: s[0], y: s[1], z: s[2], rz: s[3], o: 1, b: Math.abs(s[2]) > 100 ? 3 : 1, e: 'out' }, { t: tout - .6, x: s[0] + (s[0] < 300 ? -14 : 14), y: s[1] - 24, z: s[2], rz: s[3], o: 1, b: 2 }, { t: tout, x: s[0] + (s[0] < 300 ? -160 : 160), y: s[1] - 80, z: s[2] + 220, rz: s[3], o: 0, b: 14 }])}>${h}</div>`; });
  (spec.frags || []).forEach(f => { const a = B[f.beat], bEnd = E[f.to != null ? f.to : f.beat], s = f.pos; frs += `<div class=abs ${K([{ t: a, x: s[0] + (s[0] < 300 ? -260 : 260), y: s[1] + 40, z: s[2] - 600, rz: s[3] + 10, o: 0, b: 14 }, { t: a + .9, x: s[0], y: s[1], z: s[2], rz: s[3], o: 1, b: 1.5, e: 'out' }, { t: bEnd - .5, x: s[0], y: s[1] - 20, z: s[2], rz: s[3], o: 1, b: 1.5 }, { t: bEnd, x: s[0] + (s[0] < 300 ? -140 : 140), y: s[1] - 60, z: s[2] + 160, rz: s[3], o: 0, b: 12 }])}>${f.html}</div>`; ev('pop', a + .5, .7); });
  // top text groups
  let groups = [], cur = null;
  spec.beats.forEach((b, i) => {
    if (i === N - 1) { if (cur) { cur.end = B[i]; groups.push(cur); cur = null; } return; }
    const seg = vo.segs[i], dur = seg[1] - seg[0], txt = b.top != null ? b.top : null;
    const addWords = (text) => { const ws = []; let mode = ''; for (const part of text.split(/(\*|~)/)) { if (part === '*') { mode = mode === 't' ? '' : 't'; continue; } if (part === '~') { mode = mode === 'a' ? '' : 'a'; continue; } part.split(/\s+/).filter(Boolean).forEach(w => ws.push({ w, m: mode })); }
      const gap = Math.min(.16, dur * .7 / Math.max(1, ws.length)); ws.forEach((w, k) => { cur.words.push({ w: w.w, m: w.m, t: r2(B[i] + .18 + k * gap) }); ev('tick', B[i] + .18 + k * gap, .5); }); };
    if (b.top != null) { if (cur) { cur.end = B[i]; groups.push(cur); } cur = { t: B[i], words: [], end: total }; addWords(b.top); } else if (b.add) { addWords(b.add); }
  });
  if (cur) { cur.end = cur.end || B[N - 1]; groups.push(cur); }
  let tops = groups.map(g => `<div class=top ${K([{ t: g.t - .01, o: 0 }, { t: g.t, o: 1 }, { t: g.end - .35, o: 1 }, { t: g.end, o: 0 }])}>${g.words.map(w => `<span class="tw ${w.m}" style="animation-delay:${w.t}s">${w.w}</span>`).join(' ')}</div>`).join('');
  // keywords + pills
  let keys = '', pills = '';
  spec.beats.forEach((b, i) => {
    if (i === N - 1) return;
    if (b.key) { const [text, col] = b.key, size = Math.min(190, Math.floor(1000 / (text.length * .58))); const a = B[i] + .12, e = E[i]; keys += `<div class=key style="top:${1610 + (190 - size) / 2}px;font-size:${size}px;color:${col}" ${K([{ t: a - .01, y: 50, b: 20, o: 0, s: .96 }, { t: a + .5, y: 0, b: 0, o: 1, s: 1, e: 'out' }, { t: e - .3, y: 0, b: 0, o: 1 }, { t: e + .05, y: -30, b: 14, o: 0 }])}>${text}</div>`; ev('hit', a, .7); }
    if (b.pill) { const [icn, label] = b.pill, a = B[i] + .35, e = E[i]; pills += `<div class=pw><div class=pillx ${K([{ t: a - .01, y: 40, o: 0, s: .9, b: 8 }, { t: a + .5, y: 0, o: 1, s: 1, b: 0, e: 'out' }, { t: e - .3, o: 1, b: 0 }, { t: e + .05, y: -20, o: 0, b: 6 }])}>${ico(icn, 44)}<span>${label}</span></div></div>`; ev('pop', a, .8); }
  });
  // outro
  const t0 = B[N - 1], ou = spec.outro; let outro = `<div class=olg ${K([{ t: t0 - .01, o: 0, s: .85, b: 14 }, { t: t0 + .7, o: 1, s: 1, b: 0, e: 'out' }])}><img src="${LOGO}" style="width:880px"></div>`;
  ev('chime', t0 + .3, 1); ev('riser', t0 - 1.0, .8);
  ou.pills.forEach((p, k) => { const a = t0 + .8 + k * .45; outro += `<div class=opill style="top:${700 + k * 112}px" ${K([{ t: a - .01, y: 40, o: 0, s: .94 }, { t: a + .5, y: 0, o: 1, s: 1, e: 'out' }])}>${ico(p[0], 40)}<span>${p[1]}</span></div>`; ev('pop', a, .8); });
  const ts = t0 + .8 + ou.pills.length * .45 + .3;
  outro += `<div class=soon style="top:1330px;color:#F4F7F6" ${K([{ t: ts - .01, y: 40, o: 0, b: 16 }, { t: ts + .55, y: 0, o: 1, b: 0, e: 'out' }])}>${ou.big || 'Coming soon.'}</div><div class=sub2 style="top:1500px" ${K([{ t: ts + .5, y: 30, o: 0, b: 10 }, { t: ts + 1.0, y: 0, o: 1, b: 0, e: 'out' }])}>${ou.sub || 'Join the waitlist · Link in bio'}</div><div class=foot style="top:1640px" ${K([{ t: ts + .9, o: 0 }, { t: ts + 1.5, o: 1 }])}>A second-opinion preparation tool.<br>Not a replacement for a doctor. · ${HANDLE}</div>`;
  ev('hit', ts, .9);
  const disc = `<div class=disc ${K([{ t: 0, o: 0 }, { t: 2.2, o: 1 }, { t: t0 - .1, o: 1 }, { t: t0 + .3, o: 0 }])}>Not a doctor · Not a replacement for a doctor</div>`;
  const doc = `<!doctype html><html><head><meta charset=utf-8><style>${CSS}</style></head><body>${background(n)}<div class=stage>${ph}${frs}</div>${tops}${keys}${pills}${html}${outro}${disc}<div class=vig></div><script>${SCRIPT}</script></body></html>`;
  return { doc, total, B, E, EV, vo, N };
}

const SCRIPT = `
const ez={io:t=>t<.5?4*t*t*t:1-Math.pow(-2*t+2,3)/2,out:t=>1-Math.pow(1-t,3)};
const D={x:0,y:0,z:0,rx:0,ry:0,rz:0,s:1,o:1,b:0};
function val(keys,p,t){let a=keys[0];if(t<=a.t)return a[p]!=null?a[p]:D[p];for(let i=1;i<keys.length;i++){const b=keys[i];if(t<=b.t){const A=keys[i-1][p]!=null?keys[i-1][p]:D[p],Bv=b[p]!=null?b[p]:D[p];const k=Math.min(1,Math.max(0,(t-keys[i-1].t)/Math.max(.001,b.t-keys[i-1].t)));return A+(Bv-A)*(b.e==='out'?ez.out(k):ez.io(k));}}const l=keys[keys.length-1];return l[p]!=null?l[p]:D[p];}
function prep(){document.querySelectorAll('[data-k]').forEach(e=>{e._k=JSON.parse(e.getAttribute('data-k'));const ks=new Set();e._k.forEach(k=>Object.keys(k).forEach(x=>ks.add(x)));e._tr=['x','y','z','rx','ry','rz','s'].some(p=>ks.has(p));e._o=ks.has('o');e._b=ks.has('b');});}
function setT(t){
  document.getAnimations().forEach(a=>{a.pause();a.currentTime=t*1000;});
  document.querySelectorAll('[data-k]').forEach(e=>{const k=e._k;
    if(e._tr){const x=val(k,'x',t),y=val(k,'y',t),z=val(k,'z',t),rx=val(k,'rx',t),ry=val(k,'ry',t),rz=val(k,'rz',t),s=val(k,'s',t);
      let ex=0,ez2=0;if(e.id==='ph'){ex=Math.sin(t*1.1)*10;ez2=Math.sin(t*.8)*.8;}
      e.style.transform='translate3d('+(x)+'px,'+(y+ex)+'px,'+z+'px) rotateX('+rx+'deg) rotateY('+ry+'deg) rotateZ('+(rz+ez2)+'deg) scale('+s+')';}
    if(e._o)e.style.opacity=val(k,'o',t);
    if(e._b){const b=val(k,'b',t);e.style.filter=b>.05?'blur('+b+'px)':'none';}
  });
  document.querySelectorAll('[data-type]').forEach(e=>{const t0=+e.dataset.t0,c=+e.dataset.cps||20,n=Math.max(0,Math.floor((t-t0)*c));e.textContent=e.dataset.type.slice(0,n)+(n<e.dataset.type.length&&n>0?'▍':'');});
}`;

module.exports = { build, FR, S, icon, ico, IC, FPS, OUT, INTRO, ctxHelpers: { anim, hlA, tapE, typed }, CSS, SCRIPT };
if (require.main === module) require('./posts4.cjs').main();
