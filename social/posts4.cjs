// Post specs for videos 13-23 (second batch) + renderer.
const fs = require('fs'), path = require('path'), { spawn } = require('child_process');
const { chromium } = require('playwright');
const { build, FR, S, FPS, OUT } = require('./build4.cjs');
const C = { coral: '#F2A58E', teal: '#2EC4B6', amber: '#F2B84B', white: '#F4F7F6' };
const intro = (...x) => x;
const INTRO_STD = [FR.banner, FR.lab('ESR 32 mm/hr'), FR.file('Lab_report.pdf', '#ff6b6b'), FR.q, FR.lab('Ferritin 9'), FR.wait, FR.file('Prescription.jpg', '#F2B84B'), FR.lab('TSH 4.9 mIU/L')];
const OP = { up: ['upload', 'Upload anything'], sp: ['trend', 'Many AI specialists'], one: ['check', 'One simple answer'], ask: ['ask', 'Know what to ask'], fam: ['family', 'Whole family'], hi: ['globe', 'English · हिंदी'], warn: ['warn', 'Warning signs'], priv: ['lock', 'Private to you'], ex: ['bulb', 'Real-life examples'], chat: ['chat', 'Ask anything'] };

const specs = {
  13: { slug: 'upload-anything', intro: INTRO_STD, outro: { pills: [OP.up, OP.sp, OP.one, OP.ask] }, beats: [
    { pose: 'hero', top: 'Got a stack of medical papers?', key: ['Papers?', C.coral] },
    { pose: 'left', top: 'Prescriptions. Lab reports. Scan reports.', key: ['Add', C.teal], pill: ['doc', 'Prescriptions · Labs · Scans'] },
    { pose: 'right', top: 'A *PDF* or just a *photo.*', key: ['Snap', C.amber], pill: ['cam', 'PDF or photo'] },
    { pose: 'float', top: 'Rohini *AI* reads them together.', key: ['Read', C.white], pill: ['trend', 'Many AI specialists'] },
    { pose: 'close', top: 'One calm summary.', key: ['Summary', C.teal], pill: ['check', 'One simple answer'] },
    { pose: 'back', top: '~Upload~ once. *Understand* more.', key: ['Understand', C.teal] }, {}],
    screens: [{ from: 0, to: 0, html: c => S.home(c, { attach: 0 }) }, { from: 1, to: 2, html: c => S.upload(c, 1) }, { from: 3, to: 3, html: c => S.special(c, 3) }, { from: 4, to: 5, html: c => S.report(c, {}) }] },
  14: { slug: 'your-language', intro: [FR.lab('हिंदी'), FR.lab('English'), FR.banner, FR.q, FR.lab('Hb 10.8 g/dL'), FR.wait, FR.fact, FR.lab('Vit D 14')], outro: { pills: [OP.hi, OP.one, OP.chat, OP.ask] }, beats: [
    { pose: 'hero', top: 'Hard medical words?', key: ['Jargon?', C.coral] },
    { pose: 'left', top: '*Simple English.*', key: ['English', C.teal], pill: ['globe', 'Simple English'] },
    { pose: 'right', top: 'Or in ~Hindi.~', key: ['हिंदी', C.amber], pill: ['globe', 'English · हिंदी'] },
    { pose: 'float', top: 'Ask in *Hindi* too.', key: ['Ask', C.white], pill: ['chat', 'Ask anything'] },
    { pose: 'close', top: 'Your report. Your language.', key: ['Understand', C.teal], pill: ['check', 'In your own language'] }, {}],
    screens: [{ from: 0, to: 1, html: c => S.report(c, {}) }, { from: 2, to: 2, html: c => S.lang(c, 2) }, { from: 3, to: 3, html: c => S.chat(c, 3) }, { from: 4, to: 4, html: c => S.lang(c, 4) }] },
  15: { slug: 'whole-family', intro: [FR.person('Papa', '#F2B84B'), FR.person('Maa', '#ff8fa3'), FR.file('Knee_MRI.pdf', '#ff6b6b'), FR.lab('Thyroid report'), FR.person('You', '#2EC4B6'), FR.file('Lab_report.pdf', '#ff6b6b'), FR.lab('Ferritin 9'), FR.q], outro: { pills: [OP.fam, OP.priv, OP.one, OP.ask] }, beats: [
    { pose: 'hero', top: 'Who helps your family?', key: ['Family?', C.coral] },
    { pose: 'left', top: 'Add *Papa,* *Maa,* anyone you care for.', key: ['Add', C.teal], pill: ['family', 'Whole family'] },
    { pose: 'right', top: 'Each person *separate.*', key: ['Separate', C.amber], pill: ['list', 'Their own cases'] },
    { pose: 'float', top: 'Permission first.', key: ['Consent', C.teal], pill: ['check', 'You confirm permission'] },
    { pose: 'back', top: 'Their names stay with you.', key: ['Private', C.white], pill: ['lock', 'Names stay with you'] },
    { pose: 'close', top: 'One app. *Your whole family.*', key: ['Together', C.amber] }, {}],
    screens: [{ from: 0, to: 0, html: c => S.home(c, {}) }, { from: 1, to: 2, html: c => S.family(c, 1) }, { from: 3, to: 3, html: c => S.addp(c, 3) }, { from: 4, to: 4, html: c => S.cases(c, 4) }, { from: 5, to: 5, html: c => S.family(c, 5) }] },
  16: { slug: 'questions-for-doctor', intro: [FR.q, FR.lab('Ask: Is it serious?'), FR.wait, FR.lab('Tests I still need'), FR.fact, FR.lab('When to come back'), FR.mis, FR.lab('What to avoid')], outro: { pills: [OP.ask, OP.one, ['chat', 'Copy · WhatsApp'], OP.sp] }, beats: [
    { pose: 'hero', top: 'Doctor visits are short.', key: ['Short', C.coral] },
    { pose: 'left', top: 'So what will you *ask?*', key: ['Ask what?', C.white] },
    { pose: 'right', top: 'Rohini *AI* writes your questions.', key: ['Questions', C.teal], pill: ['ask', 'Questions for your doctor'] },
    { pose: 'float', top: '*Most important* first.', key: ['Priority', C.amber], pill: ['list', 'Most important first'] },
    { pose: 'close', top: 'Copy. Or send on *WhatsApp.*', key: ['Share', C.teal], pill: ['chat', 'Copy · WhatsApp'] },
    { pose: 'back', top: 'Walk in *prepared.*', key: ['Prepared', C.amber] }, {}],
    screens: [{ from: 0, to: 1, html: c => S.report(c, {}) }, { from: 2, to: 3, html: c => S.qs(c, 2) }, { from: 4, to: 4, html: c => S.qs(c, 4, { copy: 4, wa: 4 }) }, { from: 5, to: 5, html: c => S.report(c, { focus: { q: 5 } }) }] },
  17: { slug: 'warning-signs', intro: [FR.banner, FR.lab('Fever above 103°F'), FR.wait, FR.lab('Breathing gets hard'), FR.fact, FR.lab('Call 112 or 108'), FR.q, FR.lab('Chest pain')], outro: { pills: [OP.warn, ['list', 'At the top of your report'], ['heart', 'Help first'], OP.one] }, beats: [
    { pose: 'hero', top: 'Some symptoms *can\'t wait.*', key: ['Urgent?', C.coral] },
    { pose: 'left', top: 'Warning signs to *watch for.*', key: ['Watch', C.amber], pill: ['warn', 'Warning signs'] },
    { pose: 'close', top: 'Right at the *top.*', key: ['Top', C.teal], pill: ['list', 'At the top of your report'] },
    { pose: 'right', top: 'Emergency: *112* or *108.*', key: ['112 · 108', C.coral], pill: ['warn', 'Emergency numbers'] },
    { pose: 'float', top: 'Call for help *first.*', key: ['Help first', C.white], pill: ['heart', 'Help comes first'] }, {}],
    frags: [{ beat: 1, to: 2, pos: [650, 420, 140, 8], html: FR.banner }],
    screens: [{ from: 0, to: 1, html: c => S.home(c, {}) }, { from: 2, to: 4, html: c => S.report(c, { focus: { ban: 2 } }) }] },
  18: { slug: 'fact-uncertain-missing', intro: [FR.fact, FR.unc, FR.mis, FR.lab('Evidence'), FR.q, FR.lab('Why this matters'), FR.banner, FR.wait], outro: { pills: [['check', 'Fact'], ['ask', 'Uncertain'], ['doc', 'Missing'], OP.one] }, beats: [
    { pose: 'hero', top: 'What can you *trust?*', key: ['Trust?', C.coral] },
    { pose: 'left', top: 'Every point is *labelled.*', key: ['Labelled', C.teal], pill: ['list', 'Fact · Uncertain · Missing'] },
    { pose: 'close', top: '*Fact.* Backed by your documents.', key: ['Fact', C.teal], pill: ['check', 'Backed by your documents'] },
    { pose: 'right', top: '~Uncertain.~ Not clear yet.', key: ['Uncertain', C.amber], pill: ['ask', 'Not clear yet'] },
    { pose: 'float', top: 'Missing. What a doctor may still need.', key: ['Missing', C.coral], pill: ['doc', 'What a doctor may still need'] },
    { pose: 'back', top: 'Honest about what it doesn\'t know.', key: ['Honest', C.white], pill: ['shield', 'Honest by design'] }, {}],
    screens: [{ from: 0, to: 5, html: c => S.report(c, { focus: { fact: 2, unc: 3, mis: 4 } }) }] },
  19: { slug: 'three-ways-to-start', intro: [FR.lab('Explain my blood report'), FR.lab('Help me read a prescription'), FR.lab('Questions before surgery'), FR.file('Lab_report.pdf', '#ff6b6b'), FR.q, FR.lab('Hindi or English is fine'), FR.wait, FR.lab('Describe it in your words')], outro: { pills: [['trend', 'Explain my blood report'], ['doc', 'Read a prescription'], ['ask', 'Questions before surgery'], OP.hi] }, beats: [
    { pose: 'hero', top: 'Not sure where to *start?*', key: ['Start', C.white] },
    { pose: 'left', top: 'Tap: *Explain* my blood report.', key: ['Explain', C.teal], pill: ['trend', 'Explain my blood report'] },
    { pose: 'right', top: 'Or: *Read* my prescription.', key: ['Read', C.amber], pill: ['doc', 'Help me read a prescription'] },
    { pose: 'float', top: 'Or: *Questions* before surgery.', key: ['Prepare', C.white], pill: ['ask', 'Questions before surgery'] },
    { pose: 'close', top: 'Or ~describe~ it in your own words.', key: ['Describe', C.teal], pill: ['chat', 'Your own words'] },
    { pose: 'back', top: 'Hindi or English is fine.', key: ['हिंदी · English', C.amber], pill: ['globe', 'Hindi or English'] }, {}],
    screens: [{ from: 0, to: 5, html: c => S.home(c, { sugg: [1, 2, 3], type: [4, .5, 'Fever and cough for 2 weeks'], tap: [5, .2, 440, 628] }) }] },
  20: { slug: 'private-to-you', intro: [FR.lab('Only you'), FR.person('Papa', '#F2B84B'), FR.file('Lab_report.pdf', '#ff6b6b'), FR.lab('Names never sent to the AI'), FR.fact, FR.lab('Checked against evidence'), FR.q, FR.person('Maa', '#ff8fa3')], outro: { pills: [OP.priv, ['shield', 'Names never sent to the AI'], ['check', 'Checked against evidence'], ['heart', 'Prepares you']] }, beats: [
    { pose: 'hero', top: 'Health records are *personal.*', key: ['Personal', C.white] },
    { pose: 'left', top: 'Only *you* can see your cases.', key: ['Only you', C.teal], pill: ['lock', 'Only you can see your cases'] },
    { pose: 'right', top: 'Family names are *never* sent to the AI.', key: ['Private', C.amber], pill: ['shield', 'Names never sent to the AI'] },
    { pose: 'close', top: 'Every claim checked against *evidence.*', key: ['Checked', C.teal], pill: ['check', 'Checked against evidence'] },
    { pose: 'back', top: 'Built to *prepare* you.', key: ['Prepare', C.white], pill: ['heart', 'Prepares you for your doctor'] }, {}],
    screens: [{ from: 0, to: 0, html: c => S.home(c, {}) }, { from: 1, to: 2, html: c => S.cases(c, 1) }, { from: 3, to: 4, html: c => S.report(c, { focus: { fact: 3 } }) }] },
  21: { slug: 'many-specialists', intro: [FR.lab('Radiology'), FR.lab('Haematology'), FR.lab('Pulmonology'), FR.lab('Cardiology'), FR.lab('Medicine'), FR.fact, FR.unc, FR.mis], outro: { pills: [OP.sp, ['doc', 'Many angles'], ['chat', 'Review together'], OP.one] }, beats: [
    { pose: 'hero', top: 'One chatbot answer? *Not enough.*', key: ['One answer?', C.coral] },
    { pose: 'left', top: 'Many *AI specialists* on your case.', key: ['Specialists', C.teal], pill: ['trend', 'Many AI specialists'] },
    { pose: 'right', top: 'Each from their own *angle.*', key: ['Angles', C.amber], pill: ['doc', 'Their own angle'] },
    { pose: 'float', top: 'Then they review it *together.*', key: ['Together', C.white], pill: ['chat', 'Review together'] },
    { pose: 'close', top: 'One *simple answer.*', key: ['One answer', C.teal], pill: ['check', 'One simple answer'] }, {}],
    screens: [{ from: 0, to: 0, html: c => S.home(c, {}) }, { from: 1, to: 3, html: c => S.special(c, 1) }, { from: 4, to: 4, html: c => S.report(c, {}) }] },
  22: { slug: 'appointment-in-3-steps', intro: INTRO_STD, outro: { pills: [['upload', '1 · Upload your reports'], ['doc', '2 · Read your summary'], ['ask', '3 · Take your questions'], ['check', 'Walk in ready']] }, beats: [
    { pose: 'hero', top: 'Doctor\'s appointment *tomorrow?*', key: ['Tomorrow?', C.coral] },
    { pose: 'left', top: '*Step one.* Upload your reports.', key: ['1 · Upload', C.teal], pill: ['upload', 'Upload your reports'] },
    { pose: 'right', top: '*Step two.* Read your simple summary.', key: ['2 · Read', C.amber], pill: ['doc', 'Read your summary'] },
    { pose: 'float', top: '*Step three.* Take your questions along.', key: ['3 · Ask', C.white], pill: ['ask', 'Take your questions'] },
    { pose: 'close', top: 'Walk in *ready.*', key: ['Ready', C.teal] }, {}],
    screens: [{ from: 0, to: 0, html: c => S.home(c, {}) }, { from: 1, to: 1, html: c => S.upload(c, 1) }, { from: 2, to: 2, html: c => S.report(c, {}) }, { from: 3, to: 4, html: c => S.qs(c, 3) }] },
  23: { slug: 'be-first', intro: INTRO_STD, outro: { pills: [OP.up, OP.sp, OP.one, ['star', 'First report free']], big: 'Join the waitlist.', sub: 'Link in bio · Coming soon' }, beats: [
    { pose: 'hero', top: 'Rohini *AI* is almost here.', key: ['Soon', C.white] },
    { pose: 'left', top: '~Upload.~ *Understand.* Ask.', key: ['Ask', C.amber], pill: ['ask', 'Know what to ask'] },
    { pose: 'right', top: 'Your *first report* is free.', key: ['Free', C.teal], pill: ['star', 'First report free'] },
    { pose: 'close', top: 'Join the *waitlist.*', key: ['Join', C.amber], pill: ['heart', 'Link in bio'] }, {}],
    screens: [{ from: 0, to: 0, html: c => S.home(c, {}) }, { from: 1, to: 1, html: c => S.upload(c, 1) }, { from: 2, to: 3, html: c => S.report(c, {}) }] },
};

const sh = (cmd, args) => new Promise((res, rej) => { const p = spawn(cmd, args, { stdio: ['ignore', 'ignore', 'pipe'] }); let e = ''; p.stderr.on('data', d => e += d); p.on('close', c => c ? rej(new Error(e.slice(-800))) : res()); });

async function renderOne(browser, n) {
  const sp = specs[n], tag = `post${n}_${sp.slug}`;
  const { doc, total, B, E, EV, vo } = build(n, sp);
  const ctx = await browser.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 }); const pg = await ctx.newPage();
  await pg.setContent(doc, { waitUntil: 'load' }); await pg.evaluate(() => prep());
  const frames = Math.round(total * FPS), out = path.join(OUT, `${tag}_silent.mp4`), preview = process.env.PREVIEW;
  if (preview) { const times = preview.split(',').map(Number); for (const t of times) { await pg.evaluate(t => setT(t), t); await pg.screenshot({ path: path.join(OUT, `${tag}_t${t}.jpg`), type: 'jpeg', quality: 85 }); } await ctx.close(); return; }
  const ff = spawn('ffmpeg', ['-y', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '17', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], { stdio: ['pipe', 'ignore', 'pipe'] });
  let err = ''; ff.stderr.on('data', d => err += d); const done = new Promise((res, rej) => ff.on('close', c => c ? rej(new Error(err.slice(-600))) : res()));
  for (let f = 0; f < frames; f++) {
    await pg.evaluate(t => setT(t), f / FPS);
    const buf = await pg.screenshot({ type: 'jpeg', quality: 92 });
    if (f === Math.round(4.6 * FPS)) fs.writeFileSync(path.join(OUT, `${tag}_cover.jpg`), buf);
    if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
  }
  ff.stdin.end(); await done; await ctx.close();
  fs.writeFileSync(path.join(OUT, `${tag}.timeline.json`), JSON.stringify({ n, tag, total, B, E, EV, voFile: vo.est ? null : `vo4/p${n}.wav`, voDur: vo.dur }));
  console.log('rendered', tag, total.toFixed(1) + 's', vo.est ? '(NO VOICE YET)' : '');
}

async function main() {
  const want = process.argv.slice(3).map(Number), list = (want.length ? want : Object.keys(specs).map(Number));
  const browser = await chromium.launch(); let k = 0;
  await Promise.all(Array.from({ length: Number(process.env.PAR || 3) }, async () => { while (k < list.length) { const n = list[k++]; try { await renderOne(browser, n); } catch (e) { console.error('FAILED', n, e.message); } } }));
  await browser.close();
}
module.exports = { main, specs };
