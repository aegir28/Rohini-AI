// Thumbnail for Post 16 (Doctor visit questions): 1080x1920 + 1080x1440 grid crop.
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const B4 = require('./build4.cjs');
const { S, FR, icon, fontCss, CSS5, bgLayers } = require('./build5.cjs');
const { specs } = require('./posts5.cjs');
const OUT = path.join(__dirname, 'thumbnails'); fs.mkdirSync(OUT, { recursive: true });
const kit = specs[16].kit, ctx = { B: [0, 0, 0, 0, 0], E: [9, 9, 9, 9, 9], ev() {} };
const chip = (html, x, y, rz) => `<div style="position:absolute;left:${x}px;top:${y}px;transform:rotate(${rz}deg) scale(1.1);transform-origin:left top">${html}</div>`;
const html = `<!doctype html><html><head><meta charset=utf-8><style>${fontCss(kit)}${B4.CSS}${CSS5}:root{--fd:'Sora';--fk:'JetBrains Mono';--a:${kit.a};--t:${kit.t}}
.hl{position:absolute;left:0;right:0;text-align:center;font-family:'Sora';font-weight:800;letter-spacing:-.03em;line-height:1;text-shadow:0 10px 40px rgba(0,0,0,.45)}
.clock{position:absolute;left:150px;right:150px;top:340px;height:230px;border-radius:44px;background:rgba(5,22,39,.82);border:4px solid ${kit.a};box-shadow:0 0 90px ${kit.a}66,inset 0 0 50px ${kit.a}22;display:flex;align-items:center;justify-content:center;font-family:'JetBrains Mono';font-weight:700;font-size:176px;letter-spacing:-.05em;color:${kit.a}}
.bar{position:absolute;left:190px;right:190px;top:590px;height:14px;border-radius:14px;background:rgba(255,255,255,.14)}.bar i{display:block;width:34%;height:100%;border-radius:14px;background:#FF7A6B}
</style></head><body>${bgLayers(kit, 16)}
<div class=wmk>${icon(50)}<span>ROHINI AI</span></div>
<div class=hl style="top:262px;font-size:62px;color:#F4F7F6;font-weight:700">Doctor visits are short.</div>
<div class=clock>09:42</div><div class=bar><i></i></div>
<div class=stage style="position:absolute;inset:0">
 <div class=abs id=ph style="left:280px;top:640px;width:520px;height:1040px;transform:translate3d(0,0,0) rotateX(7deg) rotateY(20deg) rotateZ(4deg) scale(.78)"><div class=bezel></div><div class=screen><div class=scr style="opacity:1">${S.qs(ctx, 2)}<div class=pad style="margin-top:4px"><div class=qc><h4>Most important first</h4><ol><li>Chest X-ray or sputum test now?</li><li>Change the antibiotic?</li></ol></div><div class=bu style="margin-top:14px">Questions for my doctor — shared from Rohini AI</div><div class=big>Copy all questions</div></div></div></div><div class=gloss></div></div>
 ${chip(FR.lab('Is it serious?'), 30, 760, -8)}${chip(FR.lab('Tests I still need'), 640, 720, 7)}${chip(FR.lab('When to come back'), 700, 1120, -6)}${chip(FR.lab('What to avoid'), 20, 1180, 6)}
</div>
<div class=hl style="top:1380px;font-size:150px;line-height:.95;color:#F2A58E">Questions<br>ready?</div>
<div class=hl style="top:1760px;font-size:38px;font-weight:600;letter-spacing:.02em;color:rgba(244,247,246,.8)">@ai.rohinicorp</div>
<div class=vig></div></body></html>`;
(async () => {
  const b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 })).newPage();
  await pg.setContent(html, { waitUntil: 'load' }); await pg.evaluate(() => document.fonts.ready);
  await pg.evaluate(() => document.getAnimations().forEach(a => { a.pause(); a.currentTime = 12000; }));
  await pg.screenshot({ path: path.join(OUT, 'post16_thumbnail_1080x1920.png') });
  await pg.screenshot({ path: path.join(OUT, 'post16_thumbnail_grid-crop_1080x1440.png'), clip: { x: 0, y: 240, width: 1080, height: 1440 } });
  await b.close(); console.log('ok');
})();
