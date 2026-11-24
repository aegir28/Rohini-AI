// Rohini AI social video builder: posts 2-12 (post 1 = existing launch video)
// Usage: node build.cjs [postNumbers...]   e.g. WAITLIST=250 node build.cjs 12
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), { spawn } = require('child_process');
const OUT = path.join(__dirname, 'out');
const BRAND = '/home/user/sevoai/design/brand';
const uri = f => 'data:image/svg+xml;base64,' + fs.readFileSync(`${BRAND}/${f}`).toString('base64');
const LOGO = uri('rohini-logo-dark.svg'), MARK = uri('rohini-mark-dark.svg');
const WAITLIST = process.env.WAITLIST || 'XXX';
const HANDLE = '@ai.rohinicorp';

// ---------- helpers ----------
const fmt = s => s.replace(/\*(.+?)\*/g, '<span class=a>$1</span>').replace(/~(.+?)~/g, '<span class=t>$1</span>').replace(/\n/g, '<br>');
const K = t => `<div class=kick>${fmt(t)}</div>`;
const H = (t, c = 'h1') => `<div class=${c}>${fmt(t)}</div>`;
const S = t => `<div class=sub>${fmt(t)}</div>`;
const NO = `<svg viewBox="0 0 48 48" width=76 height=76><circle cx=24 cy=24 r=22 fill="#FF6B6B"/><path d="M15 15L33 33M33 15L15 33" stroke="#0B1A19" stroke-width=5 stroke-linecap=round /></svg>`;
const YES = `<svg viewBox="0 0 48 48" width=76 height=76><circle cx=24 cy=24 r=22 fill="#2EC4B6"/><path d="M13 25l8 8 14-16" stroke="#0B1A19" stroke-width=5 fill=none stroke-linecap=round stroke-linejoin=round /></svg>`;
const ARROW = `<svg viewBox="0 0 48 64" width=60 height=80><path d="M24 4v48M8 38l16 18 16-18" stroke="#F2B84B" stroke-width=6 fill=none stroke-linecap=round stroke-linejoin=round /></svg>`;

const CSS = `
*{box-sizing:border-box;margin:0;padding:0}
html,body{width:1080px;height:1920px}
body{font-family:Inter,FreeSans,'Noto Color Emoji',sans-serif;color:#F4F7F6;position:relative;overflow:hidden;background:#0B1A19}
body.clear{background:transparent}
.bg{position:absolute;inset:0}
.glow1{position:absolute;width:1300px;height:1300px;left:-420px;top:-380px;border-radius:50%;background:radial-gradient(closest-side,rgba(46,196,182,.26),transparent)}
.glow2{position:absolute;width:1100px;height:1100px;right:-480px;bottom:-250px;border-radius:50%;background:radial-gradient(closest-side,rgba(242,184,75,.14),transparent)}
.brand{position:absolute;top:130px;left:80px;right:80px;display:flex;align-items:center;gap:22px;font-weight:700;letter-spacing:.28em;font-size:40px}
.brand img{height:96px;width:72px}.brand .ai{color:#2EC4B6}
.brand .tag{margin-left:auto;font-size:30px;letter-spacing:.12em;opacity:.55;font-weight:500}
.main{position:absolute;left:80px;right:80px;top:300px;height:1060px;display:flex;flex-direction:column;justify-content:center;gap:42px}
.main.top{justify-content:flex-start}
.disc{position:absolute;left:80px;right:80px;bottom:462px;display:flex;justify-content:center}
.disc span{border:2px solid rgba(244,247,246,.28);background:rgba(244,247,246,.06);border-radius:100px;padding:16px 38px;font-size:32px;letter-spacing:.06em;font-weight:600;color:rgba(244,247,246,.82)}
.h1{font-size:144px;line-height:1.03;font-weight:800;letter-spacing:-.035em}
.h2{font-size:96px;line-height:1.08;font-weight:800;letter-spacing:-.03em}
.h3{font-size:68px;line-height:1.15;font-weight:700;letter-spacing:-.02em}
.hi .h1{font-size:112px;line-height:1.25;letter-spacing:0}.hi .h2{font-size:86px;line-height:1.3;letter-spacing:0}.hi .sub{line-height:1.45}
.sub{font-size:62px;line-height:1.3;font-weight:500;color:rgba(244,247,246,.78)}
.kick{font-size:34px;letter-spacing:.22em;text-transform:uppercase;font-weight:700;color:#2EC4B6}
.a{color:#F2B84B}.t{color:#2EC4B6}
.card{background:rgba(244,247,246,.07);border:2px solid rgba(244,247,246,.16);border-radius:44px;padding:48px 52px}
.pill{display:inline-flex;align-items:center;gap:20px;border-radius:100px;padding:26px 52px;font-weight:800;font-size:56px}
.pill.am{background:#F2B84B;color:#0B1A19}.pill.te{background:#2EC4B6;color:#0B1A19}.pill.gh{border:3px solid rgba(244,247,246,.35)}
.row{display:flex;align-items:center;gap:36px}
.center{align-items:center;text-align:center}
.phone{width:640px;height:1000px;border-radius:84px;border:10px solid #2c4a47;background:#07110f;margin:0 auto;padding:90px 34px 40px;position:relative;box-shadow:0 0 120px rgba(46,196,182,.25)}
.phone:before{content:'';position:absolute;top:26px;left:50%;margin-left:-70px;width:140px;height:30px;border-radius:20px;background:#2c4a47}
.grid{display:grid;grid-template-columns:repeat(3,1fr);gap:26px 20px}
.pdf{background:#F4F7F6;color:#0B1A19;border-radius:14px;height:196px;position:relative;padding:18px 12px;font-size:19px;font-weight:700;text-align:center;display:flex;flex-direction:column;justify-content:flex-end;gap:6px}
.pdf b{position:absolute;top:0;left:0;right:0;height:62px;background:#FF6B6B;color:#fff;border-radius:14px 14px 0 0;font-size:26px;line-height:62px;letter-spacing:.1em}
.bubble{background:#1d3532;border-radius:36px 36px 36px 8px;padding:34px 40px;font-size:50px;line-height:1.3;font-weight:600;max-width:880px}
.bubble small{display:block;font-size:30px;color:#2EC4B6;letter-spacing:.1em;margin-bottom:10px;font-weight:700}
.gauge{position:relative;height:150px;margin:40px 0 10px}
.gauge .track{position:absolute;left:0;right:0;top:56px;height:38px;border-radius:30px;background:rgba(244,247,246,.14)}
.gauge .band{position:absolute;top:56px;height:38px;border-radius:30px;background:#2EC4B6}
.gauge .mk{position:absolute;top:20px;width:34px;height:110px;margin-left:-17px;border-radius:20px;background:#F2B84B;box-shadow:0 0 40px rgba(242,184,75,.7)}
.lab{position:absolute;font-size:32px;font-weight:700;letter-spacing:.04em;white-space:nowrap}
.num{font-size:220px;font-weight:800;line-height:1;letter-spacing:-.05em}
.step{display:flex;gap:38px;align-items:center}
.circ{flex:none;width:120px;height:120px;border-radius:50%;display:flex;align-items:center;justify-content:center;font-size:62px;font-weight:800;background:#F2B84B;color:#0B1A19}
.chip{display:inline-block;border-radius:14px;padding:8px 18px;font-size:27px;font-weight:700;background:rgba(46,196,182,.18);color:#2EC4B6;border:2px solid rgba(46,196,182,.5)}
.fict{display:inline-block;background:#F2B84B;color:#0B1A19;border-radius:12px;padding:10px 22px;font-size:28px;font-weight:800;letter-spacing:.12em}
.dots{display:flex;gap:16px}.dots i{width:22px;height:22px;border-radius:50%;background:rgba(244,247,246,.25)}.dots i.on{background:#F2B84B}
`;

function bgSvg(seed) {
  let s = seed * 9301 + 49297; const r = () => (s = (s * 9301 + 49297) % 233280) / 233280;
  const pts = Array.from({ length: 26 }, () => [r() * 1080, r() * 1920]);
  let l = '';
  pts.forEach((p, i) => pts.forEach((q, j) => { if (j > i && Math.hypot(p[0] - q[0], p[1] - q[1]) < 330) l += `<line x1=${p[0]} y1=${p[1]} x2=${q[0]} y2=${q[1]} stroke="#F4F7F6" stroke-opacity=.07 stroke-width=2 />`; }));
  const d = pts.map((p, i) => `<circle cx=${p[0]} cy=${p[1]} r=${i % 6 === 0 ? 9 : 4} fill="${i % 6 === 0 ? '#F2B84B' : '#2EC4B6'}" fill-opacity=${i % 6 === 0 ? .5 : .35} />`).join('');
  return `<svg class=bg viewBox="0 0 1080 1920">${l}${d}</svg>`;
}

function page(inner, { seed = 1, lang = 'en', clear = false, brand = true, disc = true } = {}) {
  const dtxt = lang === 'hi' ? 'डॉक्टर नहीं हैं · डॉक्टर का विकल्प नहीं' : 'Not a doctor · Not a replacement for a doctor';
  return `<!doctype html><html><head><meta charset=utf-8><style>${CSS}</style></head><body class="${clear ? 'clear' : ''} ${lang === 'hi' ? 'hi' : ''}">
${clear ? '' : `${bgSvg(seed)}<div class=glow1></div><div class=glow2></div>`}
${brand ? `<div class=brand><img src="${MARK}"><span>ROHINI <span class=ai>AI</span></span><span class=tag>${HANDLE}</span></div>` : ''}
${inner}
${disc ? `<div class=disc><span>${dtxt}</span></div>` : ''}</body></html>`;
}
const main = (c, cls = '') => `<div class="main ${cls}">${c}</div>`;

// ---------- reusable visuals ----------
const PDFNAMES = ['Lab_report', 'Scan_final(2)', 'Discharge', 'Prescription', 'Report_Jan', 'IMG_2041', 'Test_results', 'Summary_v3', 'Bill_scan', 'Report_old', 'WhatsApp_doc', 'Final_FINAL'];
const pdfGrid = (n = 12) => `<div class=phone><div class=grid>${PDFNAMES.slice(0, n).map((x, i) => `<div class=pdf style="transform:rotate(${((i * 7) % 5) - 2}deg)"><b>PDF</b>${x}</div>`).join('')}</div></div>`;
const chatScene = () => main(`<div class=bubble><small>PAPA</small>📎 12 documents</div><div class=bubble style="align-self:flex-start"><small>PAPA</small>Beta, what does this mean? 🙏</div>`, '');

const flow = step => main(`<div class="center" style="display:flex;flex-direction:column;align-items:center;gap:34px">
 <div class="pill gh" style="font-size:68px">12 PDFs</div>
 ${step >= 2 ? ARROW + '<div class="pill te" style="font-size:68px">1 simple summary</div>' : ''}
 ${step >= 3 ? ARROW + '<div class="pill am" style="font-size:68px">Your questions</div>' : ''}</div>`);

const noItems = ['Diagnose', 'Prescribe', 'Stop a medicine', 'Prepare you'];
const noList = n => main(`${K('Rohini AI will not')}${noItems.slice(0, n).map((t, i) => `<div class=step>${i === 3 ? YES : NO}<div class=h2 style="${i === 3 ? 'color:#2EC4B6' : ''}">${t}</div></div>`).join('')}`);

function gauge(stage, lang = 'en') {
  const x = v => ((v - 60) / 80) * 960;
  const L = lang === 'hi' ? { val: 'आपकी value', rng: 'Normal range' } : { val: 'Your value', rng: 'Normal range' };
  const bar = `<div class=gauge><div class=track></div><div class=band style="left:${x(70)}px;width:${x(99) - x(70)}px"></div>
   <div class=lab style="left:${x(70)}px;top:104px;color:#2EC4B6">70</div><div class=lab style="left:${x(99) - 30}px;top:104px;color:#2EC4B6">99</div>
   ${stage >= 2 ? `<div class=mk style="left:${x(112)}px"></div><div class=lab style="left:${x(112) - 70}px;top:-18px;color:#F2B84B;font-size:38px">112</div>` : ''}</div>`;
  const side = `<div class=row style="gap:30px;align-items:stretch"><div class="card center" style="flex:1;text-align:center"><div class=kick style="color:#F2B84B;font-size:28px">${L.val}</div><div class=num class=a style="color:#F2B84B;font-size:180px">112</div></div>
   <div class="card center" style="flex:1;text-align:center"><div class=kick style="font-size:28px">${L.rng}</div><div class=num style="color:#2EC4B6;font-size:150px;padding-top:22px">70–99</div></div></div>`;
  if (stage === 3) return main(`<div class=kick>${lang === 'hi' ? 'उदाहरण टेस्ट' : 'Example test · fictional'}</div>${side}<div class=pill style="background:rgba(244,247,246,.1);font-size:46px;border:2px solid rgba(244,247,246,.25)">${lang === 'hi' ? 'डॉक्टर से पूछें' : 'Ask: “What does this mean for me?”'}</div>`);
  return main(`<div class=kick>${lang === 'hi' ? 'उदाहरण टेस्ट' : 'Example test · fictional'}</div><div class=card style="padding:60px 50px 40px">${bar}<div class=lab style="position:static;margin-top:20px;font-size:34px;color:rgba(244,247,246,.7)">${stage >= 2 ? `<span class=a>● ${L.val}</span> &nbsp; ` : ''}<span class=t>● ${L.rng}</span></div></div>`);
}

const qCard = (i, q) => main(`<div class=kick>Question ${i} of 5</div><div class=card style="padding:70px 60px"><div class=h2 style="font-size:92px">${fmt(q)}</div></div><div class=dots>${[1, 2, 3, 4, 5].map(k => `<i class="${k === i ? 'on' : ''}"></i>`).join('')}</div>`);

const endCard = (line = 'Launching soon', hi = false) => main(`<div class=center style="display:flex;flex-direction:column;align-items:center;gap:46px"><img src="${LOGO}" style="width:880px">
 <div class="pill am">${hi ? 'वेटलिस्ट जॉइन करें' : 'Join the waitlist'}</div><div class=sub style="color:#F4F7F6;font-size:48px">${line}</div><div class=sub style="font-size:40px">${hi ? 'लिंक bio में' : 'Link in bio'} · ${HANDLE}</div></div>`);

function reportCard(stage) {
  const spec = `<div class=row style="justify-content:center;gap:90px;margin:10px 0">${[0, 1, 2, 3].map(i => `<div style="display:flex;flex-direction:column;align-items:center;gap:14px"><div style="width:44px;height:44px;border-radius:50%;background:${i % 2 ? '#2EC4B6' : '#F2B84B'};box-shadow:0 0 40px ${i % 2 ? '#2EC4B6' : '#F2B84B'}"></div><div style="width:3px;height:70px;background:rgba(244,247,246,.3)"></div></div>`).join('')}</div>`;
  const doc = `<div class=card style="padding:36px 44px;display:flex;gap:30px;align-items:center"><div class=pdf style="width:130px;height:170px;flex:none"><b>PDF</b>Report</div><div><div class=h3>Sample report</div><div class=sub style="font-size:36px">Fictional patient · 3 pages</div></div></div>`;
  const f = (t, src) => `<div class=card style="padding:32px 40px"><div class=h3 style="font-size:54px">${t}</div><div style="margin-top:16px"><span class=chip>↳ ${src}</span></div></div>`;
  if (stage === 1) return main(`<span class=fict style="align-self:flex-start">FICTIONAL EXAMPLE</span>${H('Many *AI specialists* read your report.', 'h2')}${spec}${doc}`);
  if (stage === 2) return main(`<span class=fict style="align-self:flex-start">FICTIONAL EXAMPLE</span>${K('Your summary')}${f('Test A is above the range', 'Lab report · page 2')}${f('Medicine list has 3 items', 'Prescription · page 1')}${f('Ask: when should I return?', 'Doctor note · page 3')}`);
  return main(`<span class=fict style="align-self:flex-start">FICTIONAL EXAMPLE</span>${H('Every point links back to *its source*.', 'h2')}${f('Test A is above the range', 'Lab report · page 2')}<div style="align-self:center">${ARROW}</div>${doc}`);
}

// ---------- posts ----------
const T = (k, h, s, hc = 'h1') => main(`${k ? K(k) : ''}${H(h, hc)}${s ? S(s) : ''}`);
const posts = [];

posts.push({
  n: 2, slug: 'family-hook', scenes: [
    { d: 3.2, h: chatScene() },
    { d: 3.8, h: main(`${pdfGrid(12)}`) },
    { d: 3.8, h: T('', "You want to help.\nBut what do you *ask the doctor?*", '', 'h1') },
    { d: 1.9, h: flow(1) }, { d: 1.9, h: flow(2) }, { d: 2.6, h: flow(3) },
    { d: 3.6, h: T('', 'Rohini AI turns them into *one simple summary* and your questions.', '', 'h2') },
    { d: 3.6, h: endCard('Launching soon') },
  ],
});

posts.push({
  n: 3, slug: 'never-do', scenes: [
    { d: 3.2, h: T('', 'What Rohini AI will *never* do.', '') },
    { d: 3.0, h: noList(1) }, { d: 3.0, h: noList(2) }, { d: 3.0, h: noList(3) },
    { d: 3.6, h: noList(4) },
    { d: 4.0, h: T('', 'It helps you ~prepare~.\nYour doctor *decides*.', '', 'h1') },
    { d: 3.6, h: endCard('Launching soon') },
  ],
});

posts.push({
  n: 4, slug: 'high-on-report', scenes: [
    { d: 3.2, h: T('', "Your report says *“high”*.\nHigh compared to ~what?~", '') },
    { d: 4.6, h: main(`${gauge(1).replace(/^<div class="main ">|<\/div>$/g, '')}${S('Every lab prints a ~normal range~ next to your value.')}`) },
    { d: 5.0, h: main(`${gauge(2).replace(/^<div class="main ">|<\/div>$/g, '')}${S('Outside it is a reason to *ask your doctor*, not to panic.')}`) },
    { d: 4.2, h: T('', 'Ask your doctor:\n*“What does this mean for me?”*', '', 'h1') },
    { d: 4.6, h: gauge(3) },
    { d: 3.4, h: endCard('Launching soon') },
  ],
});

const FQ = ['What is the *main finding?*', 'What *tests* do I still need?', 'What should I *watch for* at home?', 'When should I *come back?*', 'Is there anything I should *avoid?*'];
posts.push({
  n: 5, slug: '5-questions', scenes: [
    { d: 3.2, h: T('', '5 questions to ask before you *leave the doctor’s room.*', '', 'h2') },
    ...FQ.map((q, i) => ({ d: 3.5, h: qCard(i + 1, q) })),
    { d: 3.2, h: T('', '*Save this* for your next visit. 📌', 'Rohini AI builds a personal list like this from your reports.', 'h2') },
    { d: 3.4, h: endCard('Launching soon') },
  ],
});

posts.push({
  n: 6, slug: 'hindi-normal-range', lang: 'hi', scenes: [
    { d: 3.4, h: T('', "रिपोर्ट में *‘normal range’* क्या होती है?", '') },
    { d: 4.0, h: gauge(2, 'hi') },
    { d: 4.4, h: T('', 'हर टेस्ट के सामने एक ~range~ लिखी होती है।', '', 'h2') },
    { d: 5.0, h: T('', 'value उसके बाहर है? *घबराएँ नहीं।* डॉक्टर से पूछें।', '', 'h2') },
    { d: 4.4, h: T('', 'Rohini AI इसे ~आसान हिंदी~ में समझाता है।', '', 'h2') },
    { d: 3.6, h: endCard('जल्द आ रहा है', true) },
  ],
});

// post 7: founder story -> overlays for real footage (generated separately)
posts.push({ n: 7, slug: 'founder-story', overlayOnly: true, scenes: [] });

const item = (n, ic, t) => main(`<div class=circ style="width:200px;height:200px;font-size:110px;margin-bottom:10px">${n}</div>${H(t, 'h1')}`);
posts.push({
  n: 8, slug: 'second-opinion', scenes: [
    { d: 3.4, h: T('', 'Going for a second opinion?\nBring these *4 things.*', '', 'h2') },
    { d: 3.4, h: item(1, '', 'All your *old reports*') },
    { d: 3.4, h: item(2, '', 'A list of your *medicines*') },
    { d: 3.4, h: item(3, '', 'Your *questions* written down') },
    { d: 3.4, h: item(4, '', 'A *family member*') },
    { d: 4.6, h: main(`${H('Rohini AI helps you with *all four.*', 'h2')}${[['Reports', 'All in one place'], ['Medicines', 'Listed clearly'], ['Questions', 'Ready to ask'], ['Family', 'Share one summary']].map(a => `<div class=step style="gap:28px">${YES.replace(/76/g, '64')}<div class=h3>${a[0]} <span class=sub style="font-size:42px">· ${a[1]}</span></div></div>`).join('')}`) },
    { d: 3.4, h: endCard('Launching soon') },
  ],
});

posts.push({
  n: 9, slug: 'behind-the-scenes', scenes: [
    { d: 3.0, h: T('', 'A peek inside *Rohini AI.*', '', 'h1') },
    { d: 4.6, h: reportCard(1) },
    { d: 5.0, h: reportCard(2) },
    { d: 5.0, h: reportCard(3) },
    { d: 3.4, h: endCard('Launching soon') },
  ],
});

posts.push({
  n: 10, slug: 'testers-wanted', scenes: [
    { d: 4.0, h: T('', 'We need ~30 people~ to try Rohini AI *before launch.*', '', 'h2') },
    { d: 4.6, h: main(`${K('Who')}${H('People who *help a parent* with medical reports.', 'h2')}`) },
    { d: 4.6, h: main(`${K('What you do')}${H('Try the app. Tell us *what is confusing.*', 'h2')}`) },
    { d: 4.8, h: main(`${K('How')}${H('Join the waitlist and tick *“test”*.', 'h2')}<div class="card row" style="gap:30px"><div style="width:70px;height:70px;border-radius:16px;background:#2EC4B6;display:flex;align-items:center;justify-content:center">${YES.replace('#2EC4B6', 'none').replace(/76/g, '60')}</div><div class=h3>test</div></div>`) },
    { d: 3.8, h: endCard('Join the waitlist · tick “test”') },
  ],
});

function qa(q, a, yes) { return main(`<div class=kick>Common question</div><div class=h3 style="color:rgba(244,247,246,.8)">${q}</div><div class=row style="gap:34px">${yes ? YES.replace(/76/g, '120') : NO.replace(/76/g, '120')}<div class=h1 style="font-size:150px;color:${yes ? '#2EC4B6' : '#FF6B6B'}">${a}</div></div>`); }
const qaScenes = [
  { d: 3.0, h: qa('Is it a doctor?', 'No.', false) },
  { d: 3.0, h: qa('Does it diagnose?', 'No.', false) },
  { d: 3.2, h: main(`<div class=kick>Common question</div><div class=h3 style="color:rgba(244,247,246,.8)">Which languages?</div><div class=h1 style="font-size:120px">${fmt('~English~ &\n*हिंदी*')}</div>`) },
];
const free = { d: 3.0, h: qa('Is the first report free?', 'Yes.', true) };
const when = { d: 3.0, h: main(`<div class=kick>Common question</div><div class=h3 style="color:rgba(244,247,246,.8)">When does it launch?</div><div class=h1 style="font-size:150px;color:#F2B84B">Soon.</div>`) };
const qpost = (withFree) => [{ d: 2.6, h: T('', 'Your questions, *answered.*', '', 'h1') }, ...qaScenes, ...(withFree ? [free] : []), when, { d: 3.4, h: endCard('Launching soon') }];
posts.push({ n: 11, slug: 'common-questions', scenes: qpost(true) });
posts.push({ n: 11, slug: 'common-questions_NO-FREE-CLAIM', scenes: qpost(false).map(x => ({ ...x, d: x.d + 0.5 })) });

posts.push({
  n: 12, slug: 'countdown-thank-you', scenes: [
    { d: 3.4, h: T('', '~Thank you~ for waiting.', '', 'h1') },
    { d: 4.8, h: main(`<div class="center" style="display:flex;flex-direction:column;align-items:center;gap:20px;text-align:center"><div class=num style="color:#F2B84B">${WAITLIST}</div><div class=h2>families have joined the waitlist.</div></div>`) },
    { d: 5.4, h: main(`${K('What comes next')}<div class=step>${YES.replace(/76/g, '90')}<div class=h2>Testing</div></div><div style="margin-left:36px">${ARROW.replace(/80/, '60')}</div><div class=step><div class=circ style="width:90px;height:90px;font-size:44px">★</div><div class=h2 style="color:#F2B84B">Launch</div></div>`) },
    { d: 5.0, h: T('', 'Forward this to *one person* who helps a parent.', '', 'h2') },
    { d: 3.6, h: endCard('Thank you 🙏') },
  ],
});

// ---------- render ----------
const sh = (cmd, args) => new Promise((res, rej) => { const p = spawn(cmd, args, { stdio: ['ignore', 'ignore', 'pipe'] }); let e = ''; p.stderr.on('data', d => e += d); p.on('close', c => c ? rej(new Error(e.slice(-1500))) : res()); });

async function encode(post, dir) {
  const FPS = 25, TR = 0.3, W = 1080, H_ = 1920;
  const n = post.scenes.length, args = ['-y'];
  post.scenes.forEach((s, i) => args.push('-i', path.join(dir, `s${i}.png`)));
  let f = '';
  post.scenes.forEach((s, i) => {
    const fr = Math.round((s.d + TR + 0.1) * FPS);
    f += `[${i}:v]zoompan=z='1+0.045*on/${fr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=${fr}:s=${W}x${H_}:fps=${FPS},setsar=1,format=yuv420p[v${i}];`;
  });
  const trs = ['fade', 'slideleft', 'fade', 'slideup', 'fade', 'slideleft', 'fade', 'slideup', 'fade', 'slideleft'];
  let last = 'v0', acc = 0;
  for (let i = 1; i < n; i++) { acc += post.scenes[i - 1].d; f += `[${last}][v${i}]xfade=transition=${trs[i - 1] === 'fade' ? 'fade' : trs[i - 1]}:duration=${TR}:offset=${acc.toFixed(2)}[x${i}];`; last = `x${i}`; }
  f = f.replace(/;$/, '');
  args.push('-filter_complex', f, '-map', `[${last}]`, '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-r', String(FPS), path.join(OUT, `post${String(post.n).padStart(2, '0')}_${post.slug}.mp4`));
  await sh('ffmpeg', args);
}

(async () => {
  fs.mkdirSync(OUT, { recursive: true });
  const only = process.argv.slice(2).map(Number);
  const todo = posts.filter(p => !only.length || only.includes(p.n));
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1.5 });
  const pg = await ctx.newPage();
  const shot = async (html, file, omit = false) => { await pg.setContent(html, { waitUntil: 'load' }); await pg.waitForTimeout(150); await pg.screenshot({ path: file, omitBackground: omit }); };

  for (const post of todo) {
    const tag = `post${String(post.n).padStart(2, '0')}_${post.slug}`;
    const dir = path.join(OUT, '_frames', tag); fs.mkdirSync(dir, { recursive: true });
    if (post.overlayOnly) continue;
    for (let i = 0; i < post.scenes.length; i++) await shot(page(post.scenes[i].h, { seed: post.n * 3 + i, lang: post.lang || 'en' }), path.join(dir, `s${i}.png`));
    fs.copyFileSync(path.join(dir, 's0.png'), path.join(OUT, `${tag}_cover.png`));
  }

  // Post 7 overlays (transparent, to drop on your face-to-camera clip) + end card
  if (!only.length || only.includes(7)) {
    const d7 = path.join(OUT, 'post07_founder-story_overlays'); fs.mkdirSync(d7, { recursive: true });
    await shot(page(`<div class="main top" style="top:250px">${`<div class=pill style="background:#F2B84B;color:#0B1A19;align-self:flex-start;font-size:50px;box-shadow:0 10px 40px rgba(0,0,0,.5)">Why I built Rohini AI</div>`}</div>`, { clear: true, brand: false }), path.join(d7, '1_hook-top-text.png'), true);
    await shot(page('', { clear: true, brand: false }), path.join(d7, '2_disclaimer-bar-only.png'), true);
    await shot(page(`<div class="main" style="top:1000px;height:300px;justify-content:flex-end"><div class=pill style="background:#2EC4B6;color:#0B1A19;align-self:center;font-size:54px;box-shadow:0 10px 40px rgba(0,0,0,.5)">We launch soon. Join the waitlist.</div></div>`, { clear: true, brand: false }), path.join(d7, '3_closing-line.png'), true);
    await shot(page(endCard('We launch soon'), { seed: 77 }), path.join(d7, '4_end-card.png'));
    await sh('ffmpeg', ['-y', '-loop', '1', '-framerate', '25', '-t', '3.5', '-i', path.join(d7, '4_end-card.png'), '-vf', 'scale=1080:1920,fade=in:0:8,format=yuv420p', '-c:v', 'libx264', '-crf', '18', path.join(d7, '4_end-card.mp4')]);
  }
  await browser.close();

  const jobs = todo.filter(p => !p.overlayOnly), cc = 3;
  let k = 0; await Promise.all(Array.from({ length: cc }, async () => { while (k < jobs.length) { const p = jobs[k++]; const tag = `post${String(p.n).padStart(2, '0')}_${p.slug}`; await encode(p, path.join(OUT, '_frames', tag)); console.log('done', tag); } }));
})().catch(e => { console.error(e); process.exit(1); });
