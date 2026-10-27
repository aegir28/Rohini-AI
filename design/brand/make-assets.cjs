// Regenerates every Rohini AI logo file from rohini-ai-icon.svg. Run from the repo root:
//   node design/brand/make-assets.cjs   (needs `sharp`, which mobile/node_modules provides)
const path = require("path");
const fs = require("fs");
const sharp = require(path.resolve("mobile/node_modules/sharp"));

const NAME = "Rohini AI";
const TAGLINE = "Understand your health. Ask with confidence.";
const icon = fs.readFileSync("design/brand/rohini-ai-icon.svg", "utf8");
const inner = icon.slice(icon.indexOf("</defs>") + 7, icon.lastIndexOf("</svg>"));
const defs = icon.slice(icon.indexOf("<defs>"), icon.indexOf("</defs>") + 7);
const bgRects = inner.match(/<rect[^>]*\/>/g).join("");
const fg = inner.replace(/<rect[^>]*\/>/g, "");
const svg = (vb, body) => `<svg xmlns="http://www.w3.org/2000/svg" viewBox="${vb}">${defs}${body}</svg>`;

const lockup = (dark) => {
  const ink = dark ? "#F4F5FF" : "#14173F";
  const sub = dark ? "#AEB3F0" : "#4B5090";
  return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1560 420">${defs}
<g transform="translate(20 20) scale(.38)">${bgRects}${fg}</g>
<text x="440" y="215" font-family="Poppins, 'Segoe UI', Arial, sans-serif" font-size="150" font-weight="700" letter-spacing="-3" fill="${ink}">Rohini <tspan fill="#FFB45E">AI</tspan></text>
<text x="446" y="295" font-family="Poppins, 'Segoe UI', Arial, sans-serif" font-size="46" font-weight="500" letter-spacing="1" fill="${sub}">${TAGLINE}</text></svg>`;
};

(async () => {
  const out = async (s, file, size, opts = {}) => {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    await sharp(Buffer.from(s), { density: 300 }).resize(size, opts.h ?? size, { fit: "contain", background: opts.bg ?? { r: 0, g: 0, b: 0, alpha: 0 } }).png().toFile(file);
  };
  const full = svg("0 0 1024 1024", bgRects + fg);
  // brand kit
  fs.writeFileSync("design/brand/rohini-ai-logo-for-dark-bg.svg", lockup(true));
  fs.writeFileSync("design/brand/rohini-ai-logo-for-light-bg.svg", lockup(false));
  await out(lockup(true), "design/brand/rohini-ai-logo-for-dark-bg.png", 1560, { h: 420 });
  await out(lockup(false), "design/brand/rohini-ai-logo-for-light-bg.png", 1560, { h: 420 });
  await out(full, "design/brand/rohini-ai-icon.png", 1024);
  // website
  const pub = "frontend/public/brand/";
  for (const f of fs.readdirSync(pub)) if (f.startsWith("agent-jenny-")) fs.unlinkSync(pub + f);
  for (const f of fs.readdirSync("design/brand")) if (f.startsWith("rohini-ai-") && !f.includes("make")) fs.copyFileSync("design/brand/" + f, pub + f);
  await out(full, pub + "icon-192.png", 192);
  await out(full, pub + "icon-512.png", 512);
  const maskable = svg("0 0 1024 1024", `<rect width="1024" height="1024" fill="#171A4A"/><g transform="translate(512 512) scale(.72) translate(-512 -512)">${fg}</g>`);
  await out(maskable, pub + "icon-maskable-512.png", 512);
  fs.copyFileSync("design/brand/rohini-ai-icon.svg", "frontend/src/app/icon.svg");
  await out(full, "frontend/src/app/apple-icon.png", 180);
  const ico48 = await sharp(Buffer.from(full), { density: 300 }).resize(48, 48).png().toBuffer();
  const hdr = Buffer.alloc(22);
  hdr.writeUInt16LE(1, 2); hdr.writeUInt16LE(1, 4); hdr[6] = 48; hdr[7] = 48; hdr.writeUInt16LE(1, 10); hdr.writeUInt16LE(32, 12);
  hdr.writeUInt32LE(ico48.length, 14); hdr.writeUInt32LE(22, 18);
  fs.writeFileSync("frontend/src/app/favicon.ico", Buffer.concat([hdr, ico48]));
  // Android launcher + splash sources (capacitor-assets)
  const a = "mobile/assets/";
  await out(full, a + "icon-only.png", 1024);
  await out(svg("0 0 1024 1024", `<g transform="translate(512 512) scale(.66) translate(-512 -512)">${fg}</g>`), a + "icon-foreground.png", 1024);
  await out(svg("0 0 1024 1024", bgRects.replace(/rx="232"/g, 'rx="0"')), a + "icon-background.png", 1024);
  const splash = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 2732 2732">${defs}<rect width="2732" height="2732" fill="#14171c"/>
<g transform="translate(1166 960) scale(.4)">${bgRects}${fg}</g>
<text x="1366" y="1560" text-anchor="middle" font-family="Poppins, 'Segoe UI', Arial, sans-serif" font-size="150" font-weight="700" fill="#F4F5FF">Rohini <tspan fill="#FFB45E">AI</tspan></text>
<text x="1366" y="1650" text-anchor="middle" font-family="Poppins, 'Segoe UI', Arial, sans-serif" font-size="56" font-weight="500" fill="#AEB3F0">${TAGLINE}</text></svg>`;
  await out(splash, a + "splash.png", 2732);
  fs.copyFileSync(a + "splash.png", a + "splash-dark.png");
  console.log("done");
})();
