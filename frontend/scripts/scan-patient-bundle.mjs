#!/usr/bin/env node
/**
 * Build guard: after `next build`, no JavaScript that a PATIENT page loads may contain the names of internal parts
 * (specialists, agents, the review stages, model or provider names). Operator pages ((ops)/admin) and the design preview
 * are exempt: they are not linked from the patient app. Run:  npm run build && node scripts/scan-patient-bundle.mjs
 *
 * "perspective" alone is a CSS transform name used by the animation and class-merging libraries, so only the plural
 * product word "perspectives" counts.
 */
import { existsSync, readdirSync, readFileSync, statSync } from "node:fs";
import { dirname, join, relative } from "node:path";

const root = new URL("../.next", import.meta.url).pathname;
if (!existsSync(root)) {
  console.error("No .next build found. Run `npm run build` first.");
  process.exit(2);
}
const FORBIDDEN = /specialist|\bagents?\b|perspectives|cross-?review|gemini|claude|\bgpt-|openai|anthropic|vertex ai|cardiologist|nephrologist|neurologist/i;

const walk = (dir, out = []) => {
  for (const n of readdirSync(dir)) {
    const p = join(dir, n);
    statSync(p).isDirectory() ? walk(p, out) : out.push(p);
  }
  return out;
};
const manifests = walk(join(root, "server", "app")).filter((f) => f.endsWith("page_client-reference-manifest.js"));
const exempt = (route) => route.startsWith("(ops)") || route.includes("design-preview");
const cache = new Map();
const dirty = (chunk) => {
  if (!cache.has(chunk)) {
    const file = join(root, "static", "chunks", chunk);
    cache.set(chunk, existsSync(file) ? (readFileSync(file, "utf8").match(FORBIDDEN)?.[0] ?? null) : null);
  }
  return cache.get(chunk);
};

let bad = 0;
let checked = 0;
for (const m of manifests) {
  const route = relative(join(root, "server", "app"), dirname(m));
  if (exempt(route)) continue;
  checked++;
  for (const chunk of new Set([...readFileSync(m, "utf8").matchAll(/static\/chunks\/([\w.-]+\.js)/g)].map((x) => x[1]))) {
    const hit = dirty(chunk);
    if (hit) {
      bad++;
      console.error(`PATIENT ROUTE /${route} loads ${chunk} which contains "${hit}"`);
    }
  }
}
if (bad) process.exit(1);
console.log(`ok: ${checked} patient routes, no internal names in the JavaScript they load`);
