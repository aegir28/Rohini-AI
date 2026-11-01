// @vitest-environment jsdom
import { readFileSync } from "node:fs";
import { join } from "node:path";
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { IncludedFeatures } from "@/components/credits/included-features";
import { LANGS } from "@/domain/case-report";
import { ACCEPT_ATTR } from "@/lib/upload-rules";

afterEach(cleanup);

const items = () => within(screen.getByTestId("plan-included")).getAllByRole("listitem").map((li) => li.textContent);
const source = (path: string) => readFileSync(join(process.cwd(), path), "utf8");

describe("Included in every plan", () => {
  it("lists what the website really does, in order", () => {
    render(<IncludedFeatures lang="en" web />);
    expect(screen.getByRole("heading", { name: "Included in every plan" })).toBeTruthy();
    expect(items()).toEqual([
      "Reports in English and Hindi",
      "Upload prescriptions, lab reports and scan reports (PDF or photo)",
      "A plain-language summary",
      "Questions to ask your doctor",
      "Warning signs to watch for",
      "Save your report as a PDF",
      "A report comes back automatically if an analysis does not finish",
    ]);
  });

  it("leaves out the PDF line in the phone app (not verified there) and keeps the rest", () => {
    render(<IncludedFeatures lang="en" web={false} />);
    expect(items()).toHaveLength(6);
    expect(items().join("|")).not.toMatch(/PDF as a|Save your report/);
  });

  it("keeps the 'preparation, not a diagnosis' line", () => {
    render(<IncludedFeatures lang="en" web />);
    expect(screen.getByText(/Preparation for your doctor visit, not a diagnosis/)).toBeTruthy();
    expect(screen.getByText(/does not diagnose, prescribe or give treatment advice/)).toBeTruthy();
  });

  it.each(["en", "hi", "hinglish"] as const)("claims no diagnosis, prescription, cure or guarantee, and no patient-profile promise (%s)", (lang) => {
    const { container } = render(<IncludedFeatures lang={lang} web />);
    const claims = items().join(" ");
    expect(claims).not.toMatch(/diagnos|prescrib|treat|cure|guarantee|accurate|unlimited|24\/7|निदान|इलाज|गारंटी|diagnosis|ilaaj/i);
    expect(container.textContent).not.toMatch(/profile|प्रोफ़ाइल|profiles/i); // the profile limit is not a per-plan feature
    expect(container.textContent).not.toMatch(/credit|क्रेडिट/i);
  });

  it("is in Hindi when the screen language is Hindi", () => {
    render(<IncludedFeatures lang="hi" web />);
    expect(screen.getByRole("heading", { name: "हर प्लान में शामिल" })).toBeTruthy();
    expect(items()[0]).toBe("अंग्रेज़ी और हिन्दी में रिपोर्ट");
  });
});

// Every line above must stay true: these fail if the feature behind a claim is removed.
describe("each claim is backed by the code", () => {
  it("reports in English and Hindi", () => {
    expect(LANGS).toContain("en");
    expect(LANGS).toContain("hi");
  });

  it("upload of PDF and photos, with the document kinds the case model recognises", () => {
    for (const ext of [".pdf", ".jpg", ".png"]) expect(ACCEPT_ATTR).toContain(ext);
    const classify = source("../backend/app/casemodel/classify.py");
    for (const kind of ['"prescription"', '"lab"', '"imaging_report"']) expect(classify).toContain(kind);
  });

  it("a plain-language summary, questions for the doctor and warning signs are parts of the report", () => {
    const report = source("src/domain/case-report.ts");
    expect(report).toMatch(/in_short:/);
    expect(report).toMatch(/red_flags:/);
    expect(source("src/components/report/printable-report.tsx")).toMatch(/questions, warning signs/);
    expect(source("src/i18n/app-text.ts")).toContain("questions to ask your doctor");
  });

  it("the report page offers 'Download report (PDF)', which opens the print view", () => {
    expect(source("src/components/report/report-menu.tsx")).toContain("Download report (PDF)");
    expect(source("src/app/(app)/cases/[caseId]/print/page.tsx")).toContain("window.print()");
  });

  it("a report is returned automatically when an analysis fails", () => {
    expect(source("../backend/app/orchestration/store.py")).toMatch(/refund_run|refund/);
    expect(source("../backend/app/credits/ledger.py")).toContain("credits_refund_run");
  });

  it("the patient-profile limit is one setting for every account, not a plan feature", () => {
    const config = source("../backend/app/core/config.py");
    expect(config).toMatch(/max_family_members: int = Field\(default=4/);
    expect(source("../backend/app/credits/service.py")).not.toMatch(/max_family|profiles/i);
  });
});
