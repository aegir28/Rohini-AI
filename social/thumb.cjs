// Thumbnail for Post 15 (Whole family): 1080x1920 cover + 1080x1440 grid-safe crop.
const fs = require('fs'), path = require('path');
const { chromium } = require('playwright');
const B4 = require('./build4.cjs');
const { S, FR, icon, fontCss, CSS5, bgLayers } = require('./build5.cjs');
const { specs } = require('./posts5.cjs');
const OUT = path.join(__dirname, 'thumbnails'); fs.mkdirSync(OUT, { recursive: true });
const kit = specs[15].kit, ctx = { B: [0, 0, 0, 0, 0], E: [9, 9, 9, 9, 9], ev() {} };
const chip = (html, x, y, rz, s = 1.15) => `<div style="position:absolute;left:${x}px;top:${y}px;transform:rotate(${rz}deg) scale(${s});transform-origin:left top">${html}</div>`;
const html = `<!doctype html><html><head><meta charset=utf-8><style>${fontCss(kit)}${B4.CSS}${CSS5}:root{--fd:'Outfit';--fk:'Outfit';--a:${kit.a};--t:${kit.t}}
.hl{position:absolute;left:0;right:0;text-align:center;font-family:'Outfit';font-weight:800;letter-spacing:-.035em;line-height:1;text-shadow:0 10px 40px rgba(0,0,0,.45)}
</style></head><body>${bgLayers(kit, 15)}
<div class=wmk>${icon(50)}<span>ROHINI AI</span></div>
<div class=hl style="top:262px;font-size:92px;color:#F4F7F6;font-weight:700">Who handles</div>
<div class=hl style="top:352px;font-size:176px;color:${kit.a}">everyone's</div>
<div class=hl style="top:520px;font-size:176px;color:#F4F7F6">reports?</div>
<div class=stage style="position:absolute;inset:0">
 <div class=abs id=ph style="left:280px;top:600px;width:520px;height:1040px;transform:translate3d(0,0,0) rotateX(7deg) rotateY(-20deg) rotateZ(-4deg) scale(.8)"><div class=bezel></div><div class=screen><div class=scr style="opacity:1">${S.family(ctx, 1)}<div class=pad style="margin-top:10px"><div class=cs>Recent cases</div><div class=crow>Knee MRI · Papa</div><div class=crow>Thyroid report · Maa</div><div class=crow>Fever and cough · You</div><div class=crow>Lab report · Didi</div><div class=big>＋ New case</div></div></div></div><div class=gloss></div></div>
 ${chip(FR.person('Papa', '#F2B84B'), 36, 760, -8)}${chip(FR.person('Maa', '#ff8fa3'), 700, 700, 7)}${chip(FR.person('Didi', '#B79CFF'), 740, 1130, -6)}${chip(FR.person('You', '#2EC4B6'), 30, 1200, 6)}
</div>
<div class=hl style="top:1430px;font-size:210px;color:#F2A58E">You?</div>
<div class=hl style="top:1760px;font-size:38px;font-weight:600;letter-spacing:.02em;color:rgba(244,247,246,.8)">@ai.rohinicorp</div>
<div class=vig></div></body></html>`;
(async () => {
  const b = await chromium.launch(); const pg = await (await b.newContext({ viewport: { width: 1080, height: 1920 }, deviceScaleFactor: 1 })).newPage();
  await pg.setContent(html, { waitUntil: 'load' }); await pg.evaluate(() => document.fonts.ready);
  await pg.evaluate(() => document.getAnimations().forEach(a => { a.pause(); a.currentTime = 12000; }));
  await pg.screenshot({ path: path.join(OUT, 'post15_thumbnail_1080x1920.png') });
  await pg.screenshot({ path: path.join(OUT, 'post15_thumbnail_grid-crop_1080x1440.png'), clip: { x: 0, y: 240, width: 1080, height: 1440 } });
  await b.close(); console.log('ok');
})();
