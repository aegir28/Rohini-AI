import { readFileSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

/**
 * The frontend is a server-rendered Next.js app. On Netlify it only works when Netlify's Next.js runtime turns the
 * `.next` build into a server handler; without it the bare `.next` folder is published and `/` is Netlify's 404.
 * These checks pin the configuration that makes that happen.
 */
const root = join(__dirname, "..", "..", "..");
const toml = readFileSync(join(root, "netlify.toml"), "utf8");
const noComments = toml
  .split("\n")
  .filter((line) => !line.trim().startsWith("#"))
  .join("\n");

describe("netlify.toml", () => {
  it("declares the Next.js runtime explicitly", () => {
    expect(noComments).toMatch(/\[\[plugins\]\][\s\S]*?package\s*=\s*"@netlify\/plugin-nextjs"/);
  });

  it("publishes `.next` (what the runtime expects) and builds with npm run build", () => {
    expect(noComments).toMatch(/publish\s*=\s*"\.next"/);
    expect(noComments).toMatch(/command\s*=\s*"npm run build"/);
  });

  it("does not pin the adapter version or add SPA redirects", () => {
    expect(noComments).not.toMatch(/@netlify\/plugin-nextjs@/);
    expect(noComments).not.toMatch(/\[\[redirects\]\]/);
  });

  it("holds no variable value (public variables are set in the Netlify UI)", () => {
    expect(noComments).not.toMatch(/NEXT_PUBLIC_[A-Z_]+\s*=\s*"[^"]+"/);
  });
});

describe("next.config", () => {
  const config = readFileSync(join(root, "next.config.ts"), "utf8");
  it("is not a static export (the app needs the server runtime)", () => {
    expect(config).not.toMatch(/output\s*:\s*["']export["']/);
  });
});
