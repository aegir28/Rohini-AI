import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it, vi } from "vitest";
import { renderToStaticMarkup } from "react-dom/server";

const data: Record<string, unknown> = {
  "admin-accuracy": {
    runs: [
      {
        created_at: "2026-10-13T10:00:00Z",
        git_sha: "abc1234",
        cases: 151,
        passed: true,
        scores: {
          overall: { accuracy: 1, coverage: 0.999, fields: { lab_value: { shown: 480, correct: 480, present: 481, found: 480, accuracy: 1, coverage: 0.9979 } } },
          by_case_type: { infection: { cases: 60, accuracy: 1, coverage: 1 } },
          hallucinations: [],
          top_errors: [["question", 2]],
          specialists: {
            cases: 255,
            recall: 0.65,
            precision: 0.84,
            pack_recall: 0.62,
            min_precision: 0.95,
            flagged: ["anesthesiology"],
            specialties: { anesthesiology: { cases: 5, recall: 0.8, precision: 0.41, pack_recall: 0.8, flagged: true } },
          },
        },
      },
    ],
    ratings: [{ day: "2026-10-12", rating: "correct", count: 3 }, { day: "2026-10-12", rating: "major_error", count: 1 }],
  },
  "admin-registries": {
    medicines: [
      { key: "paracetamol", name: "Paracetamol", group: "fever_pain", status: "draft", text: "Brings down fever and eases pain.", watch: "Take only the amount the doctor said." },
      { key: "metformin", name: "Metformin", group: "diabetes", status: "approved", text: "Helps the body use sugar better.", watch: "" },
    ],
    lab_ranges: [],
    red_flags: [],
    case_types: [],
    specialist_packs: [],
    must_not_miss: [],
  },
  "admin-sample-queue": [{ run_id: "r1", created_at: "2026-10-12", title: "Fever and cough", in_short: ["Your prescription has 5 medicines."] }],
};

vi.mock("@/features/case/hooks", () => ({ useIsAdmin: () => ({ data: true, status: "success" }) }));
vi.mock("@/lib/use-query", () => ({
  useQuery: (key: string) => ({ data: data[key], status: "success", error: null, reload: () => undefined }),
}));
vi.mock("next/link", () => ({ default: ({ href, children }: { href: string; children: React.ReactNode }) => <a href={href}>{children}</a> }));

import AdminAccuracyPage from "@/app/(ops)/admin/accuracy/page";
import ClinicalReviewPage from "@/app/(ops)/admin/clinical-review/page";

const text = (html: string) => html.replace(/<[^>]+>/g, " ").replace(/\s+/g, " ");

describe("the accuracy page", () => {
  const t = text(renderToStaticMarkup(<AdminAccuracyPage />));
  it("shows accuracy, coverage, hallucinations and the gate for the latest run", () => {
    for (const s of ["Accuracy", "100.00 %", "99.90 %", "Hallucinations", "Passed"]) expect(t).toContain(s);
  });
  it("shows each field, each kind of case, the top errors and the doctors' ratings", () => {
    for (const s of ["lab_value", "99.79 %", "infection", "question: 2", "4 rated: 3 correct, 0 minor error, 1 major error"]) expect(t).toContain(s);
  });
  it("flags a specialist whose precision is below the floor", () => {
    expect(t).toContain("anesthesiology: precision 41.00 %");
    expect(t).toContain("is flagged");
  });
  it("says plainly that these are not medical accuracy", () => {
    expect(t).toContain("not medical accuracy");
  });
  it("links to the other administrator pages", () => {
    const html = renderToStaticMarkup(<AdminAccuracyPage />);
    expect(html).toContain('href="/admin/errors"');
    expect(html).toContain('href="/admin/clinical-review"');
  });
});

describe("the clinical review page", () => {
  const html = renderToStaticMarkup(<ClinicalReviewPage />);
  const t = text(html);
  it("lists the items waiting for approval, with how many are approved in each registry", () => {
    expect(t).toContain("Paracetamol");
    expect(t).toContain("Brings down fever");
    expect(t).toContain("Medicines (1/2 approved)");
    expect(t).toContain("Approve");
    expect(t).not.toContain("Metformin"); // approved items are hidden until the filter is cleared
  });
  it("offers the sample reports for rating with the three ratings", () => {
    for (const s of ["Fever and cough", "Your prescription has 5 medicines.", "Correct", "Minor error", "Major error"]) expect(t).toContain(s);
  });
  it("has a Must-not-miss tab, and every tab is a registry name the migration allows", () => {
    expect(t).toContain("Must-not-miss");
    const sql = readFileSync(resolve(process.cwd(), "../supabase/migrations/20261207000001_must_not_miss_reviews.sql"), "utf8");
    const allowed = new Set([...(sql.match(/check \(registry in \(([^)]*)\)\)/)?.[1] ?? "").matchAll(/'(\w+)'/g)].map((m) => m[1]));
    const tabIds = [...html.matchAll(/role="tab"/g)].length;
    expect(allowed.has("must_not_miss")).toBe(true);
    expect(tabIds).toBe(6);
    for (const id of ["medicines", "lab_ranges", "red_flags", "case_types", "specialist_packs", "must_not_miss"]) expect(allowed.has(id)).toBe(true);
  });
});
