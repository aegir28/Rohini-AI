import { readFileSync, readdirSync, statSync } from "node:fs";
import { join } from "node:path";
import { describe, expect, it } from "vitest";

const SRC = join(__dirname, "..");
function files(dir: string, out: string[] = []): string[] {
  for (const name of readdirSync(dir)) {
    const p = join(dir, name);
    if (statSync(p).isDirectory()) {
      if (name !== "__tests__" && name !== "design-preview") files(p, out);
    } else if (/\.(ts|tsx)$/.test(name)) out.push(p);
  }
  return out;
}

/** Decision D1: a patient's report is read on screen only. No PDF, no print view, no share link, no export of the report. */
describe("the report has no PDF, print or share path (decision D1)", () => {
  const all = files(SRC).map((p) => ({ p, text: readFileSync(p, "utf8") }));
  const patient = all.filter(({ p }) => /[\\/](v2|app[\\/]\(rh\))[\\/]/.test(p));

  it("has patient screens to check", () => {
    expect(patient.length).toBeGreaterThan(10);
  });

  it("never prints, downloads a report file, or calls a share endpoint from the patient app", () => {
    for (const { p, text } of patient) {
      expect(text, p).not.toMatch(/window\.print\(|downloadReportPdf|createReportPdf|createShareLink|share-links|navigator\.share\(|\/runs\/\$\{[^}]*\}\/pdf/);
    }
  });

  it("does not invite people to save, share or print a report", () => {
    for (const { p, text } of patient) {
      expect(text, p).not.toMatch(/Save as PDF|Download PDF|Share (this )?report|Print (this )?report|Send to (a )?doctor/i);
    }
  });
});
