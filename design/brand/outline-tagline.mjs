// One-time step: turns the tagline into vector outlines (no font needed afterwards) and writes tagline-path.json.
//   cd <empty temp folder> && npm i opentype.js roboto-fontface && node <repo>/design/brand/outline-tagline.mjs
// Font: Roboto Light (Apache License 2.0). Sized and spaced to match design/rohini-logo-final.png.
import { createRequire } from "node:module";
import { readFileSync, writeFileSync } from "node:fs";
import { inflateSync } from "node:zlib";
import { join, dirname } from "node:path";
import { fileURLToPath } from "node:url";
const require = createRequire(join(process.cwd(), "x.js"));
const opentype = require("opentype.js");
// WOFF 1 is an sfnt with zlib-packed tables: unpack it to a plain font.
function woffToSfnt(w) {
  const n = w.readUInt16BE(12);
  const tables = [];
  for (let i = 0; i < n; i++) {
    const o = 44 + i * 20;
    const offset = w.readUInt32BE(o + 4), comp = w.readUInt32BE(o + 8), orig = w.readUInt32BE(o + 12);
    const raw = w.subarray(offset, offset + comp);
    tables.push({ tag: w.subarray(o, o + 4), sum: w.readUInt32BE(o + 16), data: comp < orig ? inflateSync(raw) : raw });
  }
  const head = Buffer.alloc(12 + n * 16);
  w.copy(head, 0, 4, 8); // flavor
  head.writeUInt16BE(n, 4);
  let p = 12 + n * 16;
  const parts = [head];
  tables.forEach((t, i) => {
    const o = 12 + i * 16;
    t.tag.copy(head, o);
    head.writeUInt32BE(t.sum, o + 4);
    head.writeUInt32BE(p, o + 8);
    head.writeUInt32BE(t.data.length, o + 12);
    const pad = (4 - (t.data.length % 4)) % 4;
    parts.push(t.data, Buffer.alloc(pad));
    p += t.data.length + pad;
  });
  return Buffer.concat(parts);
}
const buf = woffToSfnt(readFileSync(join(process.cwd(), "node_modules/roboto-fontface/fonts/roboto/Roboto-Light.woff")));
const font = opentype.parse(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength));

const TEXT = "Help your doctor help you";
const SIZE = 23; // px in the 1672-wide artboard: cap height about 16.5
const X0 = 178, X1 = 655.5, BASE = 284.8; // where the ink starts and ends, and the baseline
const glyphs = font.stringToGlyphs(TEXT);
const scale = SIZE / font.unitsPerEm;
// natural ink width, then the letter-spacing that stretches it to X0..X1 like the artwork
let pen = 0;
const placed = glyphs.map((g, i) => {
  const x = pen;
  pen += g.advanceWidth * scale;
  return { g, x };
});
const first = placed[0].g.getBoundingBox(), last = placed.at(-1).g.getBoundingBox();
const natural = placed.at(-1).x + last.x2 * scale - first.x1 * scale;
const spacing = (X1 - X0 - natural) / (glyphs.length - 1);
const offset = X0 - first.x1 * scale;
let d = "";
placed.forEach(({ g, x }, i) => {
  const p = g.getPath(offset + x + i * spacing, BASE, SIZE);
  d += p.toPathData(2);
});
const out = join(dirname(fileURLToPath(import.meta.url)), "tagline-path.json");
writeFileSync(out, JSON.stringify({ text: TEXT, font: "Roboto Light (Apache-2.0)", d }, null, 1));
console.log("spacing", spacing.toFixed(2), "px; path length", d.length, "->", out);
