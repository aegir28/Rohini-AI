import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import { renderToStaticMarkup } from "react-dom/server";
import { describe, expect, it, vi } from "vitest";

vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));

import { BRAND } from "@/config/brand";
import { Logo, LogoFull, LogoMark } from "@/components/layout/logo";

const REPO = join(process.cwd(), "..");
const RES = join(REPO, "mobile/android/app/src/main/res");
const xml = (rel: string) => readFileSync(join(RES, rel), "utf8");
const colors = (text: string) => [...text.matchAll(/(?:strokeColor|fillColor)="(#[0-9A-Fa-f]{6,8})"/g)].map((m) => m[1].toUpperCase()).filter((c) => c !== "#00000000");

describe("Android vector logo", () => {
  it("draws the mark in the dark colours on dark and the light colours on light", () => {
    expect(new Set(colors(xml("drawable-night/ic_rohini_mark.xml")))).toEqual(new Set(["#F4F7F6", "#F2B84B"]));
    expect(new Set(colors(xml("drawable/ic_rohini_mark.xml")))).toEqual(new Set(["#0E2523", "#E39A1C"]));
  });

  it("draws the full logo with lines, dots, a teal AI and the tagline in each mode", () => {
    const dark = colors(xml("drawable-night/ic_rohini_logo.xml"));
    for (const c of ["#F4F7F6", "#F2B84B", "#2EC4B6"]) expect(dark).toContain(c);
    const light = colors(xml("drawable/ic_rohini_logo.xml"));
    for (const c of ["#0E2523", "#E39A1C", "#0E7C74"]) expect(light).toContain(c);
    // The tagline is outlined text: one filled path far longer than any stroke.
    expect(Math.max(...[...xml("drawable/ic_rohini_logo.xml").matchAll(/pathData="([^"]+)"/g)].map((m) => m[1].length))).toBeGreaterThan(3000);
  });

  it("carries its own colours: no tint of any kind", () => {
    for (const f of ["drawable/ic_rohini_mark.xml", "drawable-night/ic_rohini_mark.xml", "drawable/ic_rohini_logo.xml", "drawable-night/ic_rohini_logo.xml"]) {
      expect(xml(f), f).not.toMatch(/android:tint|tintMode|colorFilter/i);
    }
  });

  it("makes the launcher icon the dark one: the mark on #0A1716, as an adaptive icon", () => {
    expect(xml("values/ic_launcher_background.xml")).toContain("#0A1716");
    for (const f of ["mipmap-anydpi-v26/ic_launcher.xml", "mipmap-anydpi-v26/ic_launcher_round.xml"]) {
      const t = xml(f);
      expect(t).toContain("<adaptive-icon");
      expect(t).toContain("@color/ic_launcher_background");
      expect(t).toContain("@drawable/ic_launcher_foreground");
    }
    expect(new Set(colors(xml("drawable/ic_launcher_foreground.xml")))).toEqual(new Set(["#F4F7F6", "#F2B84B"]));
    for (const d of ["mdpi", "hdpi", "xhdpi", "xxhdpi", "xxxhdpi"]) expect(existsSync(join(RES, `mipmap-${d}/ic_launcher.png`))).toBe(true);
  });

  it("shows the mark centred on #0B1A19 as the splash screen", () => {
    expect(xml("values/colors.xml")).toContain('name="splashBackground">#0B1A19');
    expect(xml("values/styles.xml")).toContain("@drawable/ic_splash_mark");
    expect(xml("drawable/splash.xml")).toContain("@drawable/ic_splash_mark");
    expect(new Set(colors(xml("drawable/ic_splash_mark.xml")))).toEqual(new Set(["#F4F7F6", "#F2B84B"]));
    expect(readFileSync(join(REPO, "mobile/capacitor.config.ts"), "utf8")).toContain('backgroundColor: "#0B1A19"');
  });

  it("no longer carries the old logo files", () => {
    const all = readdirSync(RES);
    expect(all.filter((d) => /^drawable-(land|port)/.test(d))).toEqual([]);
    for (const f of ["drawable/splash.png", "drawable-night/splash.png", "drawable-nodpi", "drawable-v24", "drawable/ic_launcher_background.xml"]) expect(existsSync(join(RES, f)), f).toBe(false);
    for (const d of all.filter((x) => x.startsWith("mipmap-") && !x.includes("anydpi"))) {
      expect(existsSync(join(RES, d, "ic_launcher_foreground.png")), d).toBe(false);
      expect(existsSync(join(RES, d, "ic_launcher_background.png")), d).toBe(false);
    }
    expect(existsSync(join(REPO, "design/brand/make-assets.cjs"))).toBe(false);
    expect(existsSync(join(REPO, "frontend/public/brand/rohini-ai-icon.svg"))).toBe(false);
  });
});

describe("the logo in the app screens", () => {
  it("is plain strokes and circles: no gradients, ids, filters or tints that could fail to draw", () => {
    const html = renderToStaticMarkup(<LogoMark />) + renderToStaticMarkup(<LogoFull />);
    expect(html).not.toMatch(/gradient|url\(#|\sid=|filter|tint|opacity|mask|clip/i);
    expect(html).toContain("fill-logo-dot");
    expect(html).toContain("stroke-logo-line");
    expect(html).toContain("stroke-logo-ai");
  });

  it("puts the 28 px mark 8 px before the name in the top bar", () => {
    const html = renderToStaticMarkup(<Logo href="/home" />);
    expect(html).toContain("gap-2"); // 8 px
    expect(html).toMatch(/<svg[^>]*class="[^"]*\bh-7\b/); // 28 px
    expect(html.replace(/<[^>]+>/g, "")).toContain("Rohini AI"); // "AI" sits in its own teal span
    expect(html).toContain("font-brand"); // Baloo 2
  });

  it("has the logo colours for light and dark, exactly as designed", () => {
    const css = readFileSync(join(process.cwd(), "src/app/globals.css"), "utf8");
    const root = css.slice(css.indexOf(":root {"), css.indexOf(".dark {"));
    const dark = css.slice(css.indexOf(".dark {"), css.indexOf(".dark ::selection"));
    for (const [name, v] of [["line", "#0e2523"], ["dot", "#e39a1c"], ["ai", "#0e7c74"]]) expect(root).toContain(`--logo-${name}: ${v};`);
    for (const [name, v] of [["line", "#f4f7f6"], ["dot", "#f2b84b"], ["ai", "#2ec4b6"]]) expect(dark).toContain(`--logo-${name}: ${v};`);
  });

  it("shows the constellation mark and the wordmark on the one Google sign-in screen", () => {
    const welcome = readFileSync(join(process.cwd(), "src/v2/screens/onboarding.tsx"), "utf8");
    expect(welcome).toContain("<Wordmark");
    expect(BRAND.tagline).toBe("Help your doctor help you");
    expect(renderToStaticMarkup(<LogoFull />)).toContain("Help your doctor help you");
  });
});
