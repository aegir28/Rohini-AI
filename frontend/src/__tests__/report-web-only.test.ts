import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");
function files(dir: string, out: string[] = []): string[] {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) {
      if (name !== "__tests__") files(p, out);
    } else if (/\.(ts|tsx)$/.test(name)) out.push(p);
  }
  return out;
}

describe("the report is shown on the website only", () => {
  const all = files(SRC).map((p) => ({ p, text: readFileSync(p, "utf8") }));

  it("has no PDF download of the report, and no call to a report PDF endpoint", () => {
    for (const { p, text } of all) {
      expect(text, p).not.toMatch(/downloadReportPdf|createReportPdf|report\.downloadPdf|\/runs\/\$\{[^}]*\}\/pdf/);
    }
  });

  it("does not invite people to save the report as a PDF", () => {
    const en = readFileSync(join(SRC, "i18n", "en.ts"), "utf8");
    expect(en).not.toMatch(/save as PDF|Download PDF/i);
  });

  it("has no print button or call: printing is switched off", () => {
    for (const { p, text } of all) {
      expect(text, p).not.toMatch(/window\.print\(/);
    }
  });
});
