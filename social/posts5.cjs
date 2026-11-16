// Specs for videos 13-23 (v5): unique style kit + signature animation per video.
const fs = require('fs'), path = require('path'), { spawn } = require('child_process');
const { chromium } = require('playwright');
const { build, OUT, FPS, VO0, S, FR, icon, ico, K, r2 } = require('./build5.cjs');
const C = { coral: '#F2A58E', teal: '#2EC4B6', amber: '#F2B84B', white: '#F4F7F6', red: '#FF6B5A', sky: '#5CC8FF', pink: '#FF9EC1', lilac: '#B79CFF', gold: '#FFD36B' };
const STD = [FR.banner, FR.lab('ESR 32 mm/hr'), FR.file('Lab_report.pdf', '#ff6b6b'), FR.q, FR.lab('Ferritin 9'), FR.wait, FR.file('Prescription.jpg', '#F2B84B'), FR.lab('TSH 4.9 mIU/L')];
const OP = { up: ['upload', 'Upload anything'], sp: ['trend', 'Many AI specialists'], one: ['check', 'One simple answer'], ask: ['ask', 'Know what to ask'], fam: ['family', 'Whole family'], hi: ['globe', 'English · हिंदी'], warn: ['warn', 'Warning signs'], priv: ['lock', 'Private to you'], ex: ['bulb', 'Real-life examples'] };
const showK = (a, b, extra = {}) => [{ t: a - .01, o: 0, ...extra.from }, { t: a + .4, o: 1, e: 'out', ...extra.to }, { t: b - .3, o: 1 }, { t: b, o: 0, ...extra.out }];
const ring = (items, a, b, cx, cy, rad, dur = 18, z = -160) => ctx => { // items orbit the phone
  const A = ctx.B[a], Bb = ctx.E[b];
  return `<div class=abs ${K(showK(A, Bb))} style="left:${cx - 450}px;top:${cy - 450}px;width:900px;height:900px;transform-style:preserve-3d"><div style="position:absolute;inset:0;animation:spin ${dur}s linear infinite">${items.map((h, i) => { const ang = i / items.length * Math.PI * 2, x = 450 + rad * Math.cos(ang), y = 450 + rad * .8 * Math.sin(ang); return `<div style="position:absolute;left:${x}px;top:${y}px;margin:-40px 0 0 -90px;animation:spin ${dur}s linear infinite reverse">${h}</div>`; }).join('')}</div></div>`;
};
const stamp = (html, beat, pos, rz = -8, out = null) => ctx => { const a = ctx.B[beat], e = out != null ? ctx.E[out] : ctx.E[beat]; ctx.ev('hit', a + .3, .8); return `<div class=abs style="left:${pos[0]}px;top:${pos[1]}px" ${K([{ t: a + .2, s: 3, o: 0, rz: rz - 12, b: 12 }, { t: a + .55, s: 1, o: 1, rz, b: 0, e: 'out' }, { t: e - .3, o: 1 }, { t: e, o: 0, b: 10 }])}>${html}</div>`; };
const numeral = (n, beat, pos, font) => ctx => `<div class=abs style="left:${pos[0]}px;top:${pos[1]}px;font-family:'${font}';font-weight:800;font-size:560px;line-height:1;color:transparent;-webkit-text-stroke:4px rgba(255,255,255,.22)" ${K([{ t: ctx.B[beat] + .05, o: 0, z: -300, s: .7 }, { t: ctx.B[beat] + .6, o: 1, z: -300, s: 1, e: 'out' }, { t: ctx.E[beat] - .3, o: 1 }, { t: ctx.E[beat], o: 0 }])}>${n}</div>`;

const specs = {
  13: { slug: 'upload-anything', kit: { top: { fam: 'Space Grotesk', w: 700 }, key: { fam: 'Space Grotesk', w: 700 }, ts: 'mask', ks: 'stamp', a: C.amber, t: C.teal, bg: { type: 'waves', c: ['#0E4D49', '#0A3835', '#071F1E'] } }, intro: STD, outro: { pills: [OP.up, OP.sp, OP.one] },
    beats: [
      { pose: 'hero', top: 'Medical papers *piling up?*', key: ['Papers?', C.coral], badge: 'STAY FOR #3' },
      { pose: 'left', top: '*One.* Upload them.', key: ['Upload', C.teal], pill: ['upload', 'PDF or photo'], badge: 'STEP 1 / 3' },
      { pose: 'right', top: '*Two.* Many AI specialists read them together.', key: ['Read', C.white], pill: ['trend', 'Many AI specialists'], badge: 'STEP 2 / 3' },
      { pose: 'close', top: '*Three.* One calm summary. Plus your questions.', key: ['Summary', C.amber], pill: ['ask', 'Questions for your doctor'], badge: 'STEP 3 / 3' }, {}],
    screens: [{ from: 0, to: 0, html: c => S.home(c, { attach: 0 }) }, { from: 1, to: 1, html: c => S.upload(c, 1) }, { from: 2, to: 2, html: c => S.special(c, 2) }, { from: 3, to: 3, html: c => S.report(c, { focus: { q: 3 } }) }],
    stageX: [numeral(1, 1, [-60, 380], 'Space Grotesk'), numeral(2, 2, [560, 420], 'Space Grotesk'), numeral(3, 3, [-30, 460], 'Space Grotesk')] },
  14: { slug: 'jargon-translator', kit: { top: { fam: 'Fraunces', w: 700 }, key: { fam: 'Fraunces', w: 800 }, ts: 'blur', ks: 'letters', a: '#FFC98A', t: '#8FD6FF', pill: 'solid', cw: .56, bg: { type: 'orbs', c: ['#1B3560', '#14284A', '#0A1730'] } }, intro: [FR.lab('हिंदी'), FR.lab('English'), FR.banner, FR.q, FR.lab('Hb 10.8 g/dL'), FR.wait, FR.fact, FR.lab('Vit D 14')], outro: { pills: [OP.hi, OP.ex, OP.one] },
    beats: [
      { pose: 'hero', top: 'Can you *read this?*', key: ['Jargon?', C.coral] },
      { pose: 'left', top: 'Rohini *AI* translates it. Simple English.', key: ['English', '#8FD6FF'], pill: ['globe', 'Simple English'] },
      { pose: 'right', top: 'Or in ~Hindi.~ हिंदी में।', key: ['हिंदी', '#FFC98A'], pill: ['globe', 'English · हिंदी'] },
      { pose: 'float', top: 'Real-life examples. *Not medical jargon.*', key: ['Clear', C.white], pill: ['bulb', 'Real-life examples'] }, {}],
    screens: [{ from: 0, to: 1, html: c => S.report(c, {}) }, { from: 2, to: 2, html: c => S.lang(c, 2) }, { from: 3, to: 3, html: c => S.report(c, { focus: { fact: 3 } }) }],
    overX: [ctx => { const a = ctx.B[0] + .35, sw = ctx.B[1] + .1, e = ctx.E[1]; return `<div class=abs style="left:90px;top:640px;width:900px;font-family:'Fraunces';text-align:center" ${K([{ t: a - .01, o: 0, s: .7, rz: -4 }, { t: a + .45, o: 1, s: 1, rz: -2, e: 'out' }, { t: e - .35, o: 1 }, { t: e, o: 0, y: -40 }])}>
      <div style="background:rgba(10,22,40,.92);border:2px solid rgba(255,255,255,.2);border-radius:40px;padding:44px 40px;box-shadow:0 40px 100px rgba(0,0,0,.5);position:relative">
        <div ${K([{ t: sw - .01, o: 1 }, { t: sw + .35, o: 0, y: -30, b: 8 }])} style="position:absolute;left:0;right:0;top:44px;font-size:76px;font-weight:800;line-height:1.05">Leucocytosis.<br><span style="color:#ff8f8f;font-size:58px;font-weight:700">Raised ESR.</span></div>
        <div ${K([{ t: sw + .1, o: 0, y: 30, b: 8 }, { t: sw + .6, o: 1, y: 0, b: 0, e: 'out' }])} style="font-size:56px;font-weight:700;line-height:1.15;color:#FFC98A;opacity:0">More white blood cells than usual.<br><span style="color:#8FD6FF;font-size:46px">A higher inflammation marker.</span></div>
        <div style="height:150px;visibility:hidden">x</div></div></div>`; }] },
  15: { slug: 'whole-family', kit: { top: { fam: 'Outfit', w: 700 }, key: { fam: 'Outfit', w: 800 }, ts: 'pop', ks: 'slide', a: C.pink, t: C.teal, cw: .55, bg: { type: 'orbs', c: ['#3B2146', '#2A1838', '#120C1E'] } }, intro: [FR.person('Papa', '#F2B84B'), FR.person('Maa', '#ff8fa3'), FR.file('Knee_MRI.pdf', '#ff6b6b'), FR.lab('Thyroid report'), FR.person('You', '#2EC4B6'), FR.file('Lab_report.pdf', '#ff6b6b'), FR.lab('Ferritin 9'), FR.q], outro: { pills: [OP.fam, OP.priv, OP.ask] },
    beats: [
      { pose: 'hero', top: 'Who handles *everyone\'s* reports?', key: ['You?', C.coral] },
      { pose: 'left', top: 'Add ~Papa.~ Add ~Maa.~ Anyone you care for.', key: ['Add', C.teal], pill: ['family', 'Whole family'] },
      { pose: 'right', top: 'Each one *separate.*', key: ['Separate', C.pink], pill: ['list', 'Their own cases'] },
      { pose: 'float', top: 'Permission *first.*', key: ['Consent', C.teal], pill: ['check', 'You confirm permission'] },
      { pose: 'close', top: 'One app. *Whole family.*', key: ['Together', C.pink] }, {}],
    screens: [{ from: 0, to: 0, html: c => S.home(c, {}) }, { from: 1, to: 2, html: c => S.family(c, 1) }, { from: 3, to: 3, html: c => S.addp(c, 3) }, { from: 4, to: 4, html: c => S.cases(c, 4) }],
    stageX: [ring([FR.person('Papa', '#F2B84B'), FR.person('Maa', '#ff8fa3'), FR.person('You', '#2EC4B6'), FR.person('Didi', '#B79CFF')], 1, 4, 540, 915, 470, 16)] },
  16: { slug: 'ten-minute-visit', kit: { top: { fam: 'Sora', w: 700 }, key: { fam: 'JetBrains Mono', w: 700, ls: '-.05em' }, ts: 'cut', ks: 'blur', a: C.sky, t: '#7CF0C8', pill: 'line', cw: .66, bg: { type: 'grid', c: ['#0B3250', '#082640', '#051627'] } }, intro: [FR.q, FR.lab('Ask: Is it serious?'), FR.wait, FR.lab('Tests I still need'), FR.fact, FR.lab('When to come back'), FR.mis, FR.lab('What to avoid')], outro: { pills: [OP.ask, ['chat', 'Copy · WhatsApp'], OP.one] },
    beats: [
      { pose: 'hero', top: 'Doctor visits are short. *Questions ready?*', key: ['Ready?', C.coral], badge: { clock: 600, rate: 22 } },
      { pose: 'left', top: 'Upload. Rohini *AI* reads your case.', key: ['Upload', '#7CF0C8'], pill: ['upload', 'Upload your reports'], badge: { clock: 600, rate: 22 } },
      { pose: 'right', top: 'It writes *your questions.* Most important first.', key: ['Priority', C.sky], pill: ['list', 'Most important first'], badge: { clock: 600, rate: 22 } },
      { pose: 'close', top: 'Copy. Or send on *WhatsApp.*', key: ['Share', '#7CF0C8'], pill: ['chat', 'Copy · WhatsApp'], badge: { clock: 600, rate: 22 } },
      { pose: 'float', top: 'Walk in *prepared.*', key: ['Prepared', C.sky], badge: { clock: 600, rate: 22 } }, {}],
    screens: [{ from: 0, to: 1, html: c => S.report(c, {}) }, { from: 2, to: 2, html: c => S.qs(c, 2) }, { from: 3, to: 3, html: c => S.qs(c, 3, { copy: 3, wa: 3 }) }, { from: 4, to: 4, html: c => S.report(c, { focus: { q: 4 } }) }] },
  17: { slug: 'cant-wait-symptoms', kit: { top: { fam: 'Anton', w: 400, case: 'uppercase', ls: '.02em' }, key: { fam: 'Anton', w: 400, case: 'uppercase', ls: '.01em' }, ts: 'cut', ks: 'glitch', a: '#FFB347', t: '#FF6B5A', pill: 'solid', cw: .46, keyMax: 230, bg: { type: 'lines', c: ['#3A1214', '#1F0F10', '#0B0A0A'] } }, intro: [FR.banner, FR.lab('Fever above 103°F'), FR.wait, FR.lab('Breathing gets hard'), FR.fact, FR.lab('Call 112 or 108'), FR.q, FR.lab('Chest pain')], outro: { pills: [OP.warn, ['list', 'At the top of your report'], ['heart', 'Help comes first']] },
    beats: [
      { pose: 'hero', top: 'Some symptoms *can\'t wait.*', key: ['Urgent?', '#FF8A7A'], badge: 'READ THIS' },
      { pose: 'left', top: 'Warning signs to *watch for.*', key: ['Watch', '#FFB347'], pill: ['warn', 'Warning signs'] },
      { pose: 'close', top: 'Right at the *top.*', key: ['Top', '#FF8A7A'], pill: ['list', 'At the top of your report'] },
      { pose: 'right', top: 'Emergency: *112* or *108.*', key: ['112 · 108', '#FF8A7A'], pill: ['warn', 'Emergency numbers'] },
      { pose: 'float', top: 'Call for help *first.*', key: ['Help first', C.white], pill: ['heart', 'Help comes first'] }, {}],
    frags: [{ beat: 1, to: 2, pos: [690, 430, 140, 8], html: FR.banner }],
    screens: [{ from: 0, to: 1, html: c => S.home(c, {}) }, { from: 2, to: 4, html: c => S.report(c, { focus: { ban: 2 } }) }] },
  18: { slug: 'three-labels', kit: { top: { fam: 'Bricolage Grotesque', w: 700 }, key: { fam: 'Bricolage Grotesque', w: 800 }, ts: 'pop', ks: 'stamp', a: C.amber, t: C.teal, bg: { type: 'hex', c: ['#0C4642', '#093633', '#061D1C'] } }, intro: [FR.fact, FR.unc, FR.mis, FR.lab('Evidence'), FR.q, FR.lab('Why this matters'), FR.banner, FR.wait], outro: { pills: [['check', 'Fact'], ['ask', 'Uncertain'], ['doc', 'Missing']] },
    beats: [
      { pose: 'hero', top: 'Every point gets *one of 3 labels.*', key: ['3 labels', C.white], badge: 'THE LAST ONE MATTERS' },
      { pose: 'close', top: '*Fact.* Backed by your documents.', key: ['Fact', C.teal], pill: ['check', 'Backed by your documents'], badge: '1 / 3' },
      { pose: 'right', top: '~Uncertain.~ Not clear yet.', key: ['Uncertain', C.amber], pill: ['ask', 'Not clear yet'], badge: '2 / 3' },
      { pose: 'float', top: 'Missing. What a doctor *may still need.*', key: ['Missing', C.coral], pill: ['doc', 'What a doctor may still need'], badge: '3 / 3' },
      { pose: 'back', top: 'Honest about what it *doesn\'t know.*', key: ['Honest', C.white], pill: ['shield', 'Honest by design'] }, {}],
    screens: [{ from: 0, to: 4, html: c => S.report(c, { focus: { fact: 1, unc: 2, mis: 3 } }) }],
    overX: [stamp(`<div style="font-size:78px;font-weight:800;color:#04211e;background:${C.teal};padding:10px 34px;border-radius:18px;border:4px solid #fff;font-family:'Bricolage Grotesque'">FACT</div>`, 1, [640, 520], 7), stamp(`<div style="font-size:78px;font-weight:800;color:#2b1d00;background:${C.amber};padding:10px 34px;border-radius:18px;border:4px solid #fff;font-family:'Bricolage Grotesque'">UNCERTAIN</div>`, 2, [350, 560], -6), stamp(`<div style="font-size:78px;font-weight:800;color:#2b0f08;background:${C.coral};padding:10px 34px;border-radius:18px;border:4px solid #fff;font-family:'Bricolage Grotesque'">MISSING</div>`, 3, [560, 640], 6)] },
  19: { slug: 'three-ways-to-start', kit: { top: { fam: 'Manrope', w: 800 }, key: { fam: 'Manrope', w: 800 }, ts: 'mask', ks: 'slide', a: C.lilac, t: C.teal, pill: 'solid', bg: { type: 'rings', c: ['#1F2C5A', '#16204A', '#0A1230'] } }, intro: [FR.lab('Explain my blood report'), FR.lab('Help me read a prescription'), FR.lab('Questions before surgery'), FR.file('Lab_report.pdf', '#ff6b6b'), FR.q, FR.lab('Hindi or English is fine'), FR.wait, FR.lab('Describe it in your words')], outro: { pills: [['trend', 'Explain my blood report'], ['doc', 'Read a prescription'], OP.hi] },
    beats: [
      { pose: 'hero', top: 'Three ways to start. *The last is easiest.*', key: ['Start', C.white], badge: 'STAY FOR #3' },
      { pose: 'left', top: '*One.* Explain my blood report.', key: ['Explain', C.teal], pill: ['trend', 'Explain my blood report'], badge: '1 / 3' },
      { pose: 'right', top: '*Two.* Help me read a prescription.', key: ['Read', C.lilac], pill: ['doc', 'Help me read a prescription'], badge: '2 / 3' },
      { pose: 'close', top: '*Three.* Describe it in your own words.', key: ['Describe', C.teal], pill: ['chat', 'Hindi or English is fine'], badge: '3 / 3' }, {}],
    screens: [{ from: 0, to: 3, html: c => S.home(c, { sugg: [1, 2, null], type: [3, .6, 'Fever and cough for 2 weeks'], tap: [3, .2, 440, 628] }) }] },
  20: { slug: 'private-to-you', kit: { top: { fam: 'Syne', w: 800 }, key: { fam: 'Syne', w: 800, case: 'uppercase', ls: '-.01em' }, ts: 'blur', ks: 'outline', a: '#7FE3D6', t: C.amber, cw: .74, keyMax: 170, bg: { type: 'net', c: ['#0A2C3A', '#08202C', '#051218'] } }, intro: [FR.lab('Only you'), FR.person('Papa', '#F2B84B'), FR.file('Lab_report.pdf', '#ff6b6b'), FR.lab('Names never sent to the AI'), FR.fact, FR.lab('Checked against evidence'), FR.q, FR.person('Maa', '#ff8fa3')], outro: { pills: [OP.priv, ['shield', 'Names never sent to the AI'], ['check', 'Checked against evidence']] },
    beats: [
      { pose: 'hero', top: 'Your records are *personal.*', key: ['Personal', C.white] },
      { pose: 'left', top: 'Only *you* can see your cases.', key: ['Only you', '#7FE3D6'], pill: ['lock', 'Only you can see your cases'] },
      { pose: 'right', top: 'Family names are *never* sent to the AI.', key: ['Private', C.amber], pill: ['shield', 'Names never sent to the AI'] },
      { pose: 'close', top: 'Every claim checked against *evidence.*', key: ['Checked', '#7FE3D6'], pill: ['check', 'Checked against evidence'] },
      { pose: 'back', top: 'Built to *prepare* you.', key: ['Prepare', C.white], pill: ['heart', 'Prepares you for your doctor'] }, {}],
    screens: [{ from: 0, to: 0, html: c => S.home(c, {}) }, { from: 1, to: 2, html: c => S.cases(c, 1) }, { from: 3, to: 4, html: c => S.report(c, { focus: { fact: 3 } }) }],
    stageX: [ctx => `<div class=abs style="left:90px;top:455px;width:900px;height:900px" ${K(showK(ctx.B[1], ctx.E[2]))}><svg viewBox="0 0 120 140" width=900 height=1050 style="position:absolute;left:0;top:-60px;opacity:.55"><path d="M60 8L108 26V68C108 98 86 122 60 132C34 122 12 98 12 68V26Z" fill="rgba(127,227,214,.08)" stroke="#7FE3D6" stroke-width=1.6 stroke-linejoin=round stroke-dasharray=420 stroke-dashoffset=420 style="animation:drawl 1.6s ${ctx.B[1] + .1}s ease-out forwards"/></svg></div>`] },
  21: { slug: 'many-specialists', kit: { top: { fam: 'Unbounded', w: 600 }, key: { fam: 'Unbounded', w: 800 }, ts: 'pop', ks: 'letters', a: C.amber, t: C.teal, cw: .78, keyMax: 150, bg: { type: 'net', c: ['#102A4C', '#0B1D38', '#060E20'] } }, intro: [FR.lab('Radiology'), FR.lab('Haematology'), FR.lab('Pulmonology'), FR.lab('Cardiology'), FR.lab('Medicine'), FR.fact, FR.unc, FR.mis], outro: { pills: [OP.sp, ['chat', 'Review together'], OP.one] },
    beats: [
      { pose: 'hero', top: 'One chatbot answer? *Not enough.*', key: ['1 answer?', C.coral] },
      { pose: 'left', top: 'Many *AI specialists* on your case.', key: ['Specialists', C.teal], pill: ['trend', 'Many AI specialists'] },
      { pose: 'right', top: 'Each from their own *angle.*', key: ['Angles', C.amber], pill: ['doc', 'Their own angle'] },
      { pose: 'float', top: 'Then they review *together.*', key: ['Together', C.white], pill: ['chat', 'Review together'] },
      { pose: 'close', top: 'One *simple answer.*', key: ['1 answer', C.teal], pill: ['check', 'One simple answer'] }, {}],
    screens: [{ from: 0, to: 0, html: c => S.home(c, {}) }, { from: 1, to: 3, html: c => S.special(c, 1) }, { from: 4, to: 4, html: c => S.report(c, {}) }],
    stageX: [ring(['Radiology', 'Haematology', 'Medicine', 'Pulmonology', 'Cardiology'].map(s => `<div class="fr lab" style="background:rgba(10,20,40,.92);border-color:rgba(242,184,75,.6)"><span style="color:#F2B84B">●</span> ${s}</div>`), 1, 3, 540, 915, 480, 14)] },
  22: { slug: 'do-this-tonight', kit: { top: { fam: 'Poppins', w: 800 }, key: { fam: 'Poppins', w: 800 }, ts: 'mask', ks: 'slide', a: '#FFB35C', t: C.teal, pill: 'solid', bg: { type: 'waves', c: ['#4A3314', '#2C2616', '#0F1D1A'] } }, intro: STD, outro: { pills: [['upload', '1 · Upload your reports'], ['doc', '2 · Read your summary'], ['ask', '3 · Take your questions']] },
    beats: [
      { pose: 'hero', top: 'Appointment tomorrow? *Do this tonight.*', key: ['Tonight', C.coral], badge: '3 STEPS' },
      { pose: 'left', top: '*Step one.* Upload your reports.', key: ['1 · Upload', C.teal], pill: ['upload', 'Upload your reports'], badge: '1 / 3' },
      { pose: 'right', top: '*Step two.* Read your simple summary.', key: ['2 · Read', '#FFB35C'], pill: ['doc', 'Read your summary'], badge: '2 / 3' },
      { pose: 'float', top: '*Step three.* Take your questions along.', key: ['3 · Ask', C.white], pill: ['ask', 'Take your questions'], badge: '3 / 3' },
      { pose: 'close', top: 'Walk in *ready.*', key: ['Ready', C.teal] }, {}],
    screens: [{ from: 0, to: 0, html: c => S.home(c, {}) }, { from: 1, to: 1, html: c => S.upload(c, 1) }, { from: 2, to: 2, html: c => S.report(c, {}) }, { from: 3, to: 4, html: c => S.qs(c, 3) }],
    stageX: [ctx => `<div class=abs style="left:-70px;top:470px" ${K([{ t: ctx.B[1], x: -300, o: 0 }, { t: ctx.B[1] + .6, x: 0, o: 1, e: 'out' }, { t: ctx.E[4] - .3, o: 1 }, { t: ctx.E[4], o: 0 }])}><div class="fr" style="width:300px;font-size:22px;font-weight:700;background:rgba(40,28,12,.94);border-color:#FFB35C">${['Upload reports', 'Read summary', 'Take questions'].map((s, k) => `<div style="display:flex;gap:12px;align-items:center;margin:8px 0"><span style="width:28px;height:28px;border-radius:8px;border:2.5px solid #FFB35C;display:inline-flex;align-items:center;justify-content:center"><svg viewBox="0 0 24 24" width=20 height=20 fill=none stroke="#FFB35C" stroke-width=3.5 stroke-linecap=round stroke-linejoin=round style="opacity:0;animation:popin .3s ${ctx.B[k + 1] + 1.0}s both"><path d="M5 12.5l4.500 4.500L19 7"/></svg></span>${s}</div>`).join('')}</div></div>`] },
  23: { slug: 'try-it-today', kit: { top: { fam: 'DM Serif Display', w: 400, ls: '0' }, key: { fam: 'DM Serif Display', w: 400, ls: '-.01em' }, ts: 'blur', ks: 'letters', a: C.gold, t: C.teal, cw: .5, bg: { type: 'orbs', c: ['#3C2F10', '#1F2A22', '#0B1A18'] } }, intro: STD, outro: { pills: [OP.up, OP.sp, ['star', 'First report free']], cta: 'Try Rohini AI' },
    beats: [
      { pose: 'hero', top: 'Medical reports. *Finally explained.*', key: ['Explained', C.teal] },
      { pose: 'left', top: '~Upload.~ *Understand.* Know what to ask.', key: ['Ask', C.gold], pill: ['ask', 'Know what to ask'] },
      { pose: 'right', top: 'Your *first report* is free.', key: ['Free', C.teal], pill: ['star', 'First report free'] },
      { pose: 'close', top: 'Try Rohini AI *today.*', key: ['Try it', C.gold], pill: ['heart', 'Link in bio'] }, {}],
    screens: [{ from: 0, to: 0, html: c => S.home(c, {}) }, { from: 1, to: 1, html: c => S.upload(c, 1) }, { from: 2, to: 3, html: c => S.report(c, {}) }],
    overX: [ctx => `<div class=abs style="left:640px;top:520px" ${K([{ t: ctx.B[2] + .2, s: 0, o: 0, rz: -30 }, { t: ctx.B[2] + .7, s: 1, o: 1, rz: 10, e: 'out' }, { t: ctx.E[3] - .3, o: 1 }, { t: ctx.E[3], o: 0 }])}><div style="width:300px;height:300px;border-radius:50%;background:${C.gold};color:#2b2000;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;font-family:'DM Serif Display';font-size:58px;line-height:1;box-shadow:0 0 80px ${C.gold}88;animation:spin 14s linear infinite"><div style="animation:spin 14s linear infinite reverse">FIRST<br>REPORT<br><b style="font-size:84px">FREE</b></div></div></div>`] },
};

const sh = (cmd, args) => new Promise((res, rej) => { const p = spawn(cmd, args, { stdio: ['ignore', 'ignore', 'pipe'] }); let e = ''; p.stderr.on('data', d => e += d); p.on('close', c => c ? rej(new Error(e.slice(-800))) : res()); });
async function renderOne(browser, n) {
  const sp = specs[n], tag = `post${n}_${sp.slug}`, vf = path.join(__dirname, 'vo4', `p${n}.json`);
  const vo = JSON.parse(fs.readFileSync(vf));
  const { doc, total, B, E, EV } = build(n, sp, vo, sp.kit);
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 }); const pg = await ctx.newPage();
  await pg.setContent(doc, { waitUntil: 'load' }); await pg.evaluate(() => document.fonts.ready); await pg.evaluate(() => prep());
  const preview = process.env.PREVIEW;
  if (preview) { for (const t of preview.split(',').map(Number)) { await pg.evaluate(t => setT(t), t); await pg.screenshot({ path: path.join(OUT, `${tag}_t${t}.jpg`), type: 'jpeg', quality: 85 }); } await ctx.close(); return; }
  const frames = Math.round(total * FPS), out = path.join(OUT, `${tag}_silent.mp4`);
  const ff = spawn('ffmpeg', ['-y', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], { stdio: ['pipe', 'ignore', 'pipe'] });
  let err = ''; ff.stderr.on('data', d => err += d); const done = new Promise((res, rej) => ff.on('close', c => c ? rej(new Error(err.slice(-600))) : res()));
  for (let f = 0; f < frames; f++) { await pg.evaluate(t => setT(t), f / FPS); const buf = await pg.screenshot({ type: 'jpeg', quality: 92 }); if (f === Math.round(1.7 * FPS)) fs.writeFileSync(path.join(OUT, `${tag}_cover.jpg`), buf); if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r)); }
  ff.stdin.end(); await done; await ctx.close();
  fs.writeFileSync(path.join(OUT, `${tag}.timeline.json`), JSON.stringify({ n, tag, total, B, E, EV, voFile: `vo4/p${n}.wav`, voOff: VO0, voDur: vo.dur, temp: !!vo.temp }));
  console.log('rendered', tag, total.toFixed(1) + 's', vo.temp ? '(temp voice)' : '');
}
async function main() {
  const want = process.argv.slice(2).filter(a => /^\d+$/.test(a)).map(Number), list = want.length ? want : Object.keys(specs).map(Number);
  const browser = await chromium.launch(); let k = 0;
  await Promise.all(Array.from({ length: Number(process.env.PAR || 3) }, async () => { while (k < list.length) { const n = list[k++]; try { await renderOne(browser, n); } catch (e) { console.error('FAILED', n, e.message); } } }));
  await browser.close();
}
if (require.main === module) main();
module.exports = { specs };
