// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ReportItem } from "@/domain/types";

const h = vi.hoisted(() => ({
  caseStatus: "complete" as string,
  runId: "run-9" as string | undefined,
  report: { status: "success" as const, data: undefined as unknown, reload: vi.fn() },
  caseReport: { status: "success" as const, data: undefined as unknown, reload: vi.fn() },
  questions: { status: "success" as const, data: undefined as unknown, reload: vi.fn() },
}));
vi.mock("@/features/case/hooks", () => ({
  useReport: () => h.report,
  useCaseReport: () => h.caseReport,
  useQuestions: () => h.questions,
  useCase: () => ({ data: { status: h.caseStatus, runId: h.runId } }),
}));
vi.mock("@/features/trace/trace-context", () => ({
  useTraceContext: () => ({ caseId: "c1", activeId: null, hrefFor: (id: string) => `/cases/c1?evidence=${id}`, close: vi.fn() }),
}));
vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));

import { ReportMessage } from "@/components/app/report-message";

const item = (id: string, text: string, kind: ReportItem["kind"], flag?: ReportItem["flag"]): ReportItem => ({ id, text, kind, flag, evidenceIds: [`e-${id}`] });
const section = (number: number, items: ReportItem[]) => ({ number, type: "bullets", items });
const sections = [
  section(1, [item("s1", "Your blood count shows a raised white cell count.", "patient_fact")]),
  section(2, [
    item("f1", "WBC 13,800/µL, above the lab's range of 4,000–11,000", "patient_fact"),
    item("f2", "This usually points to the body fighting something.", "interpretation"),
    item("f3", "Whether this is still an infection or something else", "interpretation", "uncertain"),
    item("f4", "A chest X-ray, which doctors often ask for here", "patient_fact", "missing"),
    item("f5", "Two reviews read the scan differently", "interpretation", "disagreement"),
  ]),
];

beforeEach(() => {
  h.runId = "run-9";
  h.report.data = { sections };
  h.caseReport.data = { urgent: { show: false } };
  h.questions.data = [
    { id: "q2", text: "Is a sputum test needed?", priority: 2 },
    { id: "q1", text: "Do I need a chest X-ray now?", priority: 1 },
  ];
});
afterEach(cleanup);

describe("the report as a message", () => {
  it("offers to send the case to a clinic near me, with the case and its run, under the questions", () => {
    render(<ReportMessage caseId="c1" lang="en" />);
    const link = screen.getByRole("link", { name: /Send this to a clinic near me/ });
    expect(link.getAttribute("href")).toBe("/nearby/?case=c1&run=run-9");
    const text = screen.getByTestId("report-message").textContent ?? "";
    expect(text.indexOf("Send this to a clinic near me")).toBeGreaterThan(text.indexOf("questions to ask your doctor"));
  });

  it("hides that button when the case has no run", () => {
    h.runId = undefined;
    render(<ReportMessage caseId="c1" lang="en" />);
    expect(screen.queryByTestId("send-to-clinic")).toBeNull();
  });

  it("says it in Hindi too", () => {
    render(<ReportMessage caseId="c1" lang="hi" />);
    expect(screen.getByTestId("send-to-clinic").textContent).toContain("क्लीनिक");
  });

  it("puts the summary, then the findings, then the questions", () => {
    render(<ReportMessage caseId="c1" lang="en" />);
    const root = screen.getByTestId("report-message");
    const order = ["Your blood count shows", "What was found", "2 questions to ask your doctor"].map((s) => (root.textContent ?? "").indexOf(s));
    expect(order.every((n) => n >= 0)).toBe(true);
    expect([...order].sort((a, b) => a - b)).toEqual(order);
  });

  it("shows only the first three findings, and says how many more the full report has", () => {
    render(<ReportMessage caseId="c1" lang="en" />);
    expect(screen.getAllByTestId("finding-row")).toHaveLength(3);
    expect(screen.getByTestId("more-findings").textContent).toBe("2 more in the full report");
  });

  it("gives every finding its label and an Evidence button", () => {
    render(<ReportMessage caseId="c1" lang="en" />);
    const rows = screen.getAllByTestId("finding-row");
    expect(rows.map((r) => r.getAttribute("data-label"))).toEqual(["fact", "interpretation", "uncertain"]);
    for (const row of rows) {
      const link = within(row).getByRole("link", { name: /Evidence/ });
      expect(link.getAttribute("href")).toMatch(/\?evidence=/);
    }
    expect(within(rows[0]!).getByText("Fact")).toBeTruthy();
  });

  it("shows the questions right away, after the findings, and then the full-report button", () => {
    render(<ReportMessage caseId="c1" lang="en" />);
    const root = screen.getByTestId("report-message");
    expect(within(screen.getByTestId("questions-card")).getAllByRole("listitem")).toHaveLength(2);
    const text = root.textContent ?? "";
    expect(text.indexOf("What was found")).toBeLessThan(text.indexOf("2 questions to ask your doctor"));
    expect(text.indexOf("2 questions to ask your doctor")).toBeLessThan(text.indexOf("Open the full report"));
    expect(text).not.toContain("Your review is ready"); // no filler line before the answer
  });

  it("shows no urgent note unless the report has one", () => {
    render(<ReportMessage caseId="c1" lang="en" />);
    expect(screen.queryByTestId("urgent-note")).toBeNull();
  });

  it("puts the urgent note first, with 112 and 108", () => {
    h.caseReport.data = {
      urgent: { show: true, text: { en: "See a doctor today if the fever is above 103°F.", simple: "", hi: "", hinglish: "" } },
    };
    render(<ReportMessage caseId="c1" lang="en" />);
    const root = screen.getByTestId("report-message");
    const note = screen.getByTestId("urgent-note");
    expect(note.textContent).toContain("See a doctor today if the fever is above 103°F.");
    expect(within(note).getByRole("link", { name: "112" }).getAttribute("href")).toBe("tel:112");
    expect(within(note).getByRole("link", { name: "108" }).getAttribute("href")).toBe("tel:108");
    expect((root.textContent ?? "").indexOf("Urgent")).toBeLessThan((root.textContent ?? "").indexOf("Your blood count shows"));
  });

  it("lists the questions most important first and can copy, share and save them", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    render(<ReportMessage caseId="c1" lang="en" />);
    const card = screen.getByTestId("questions-card");
    const items = within(card).getAllByRole("listitem").map((li) => li.textContent);
    expect(items).toEqual(["Do I need a chest X-ray now?", "Is a sputum test needed?"]);
    await userEvent.click(within(card).getByRole("button", { name: "Copy" }));
    expect(writeText).toHaveBeenCalledWith("Questions for my doctor\n\n1. Do I need a chest X-ray now?\n2. Is a sputum test needed?");
    expect(await within(card).findByRole("button", { name: "Copied" })).toBeTruthy();
    expect(within(card).getByRole("link", { name: "WhatsApp" }).getAttribute("href")).toMatch(/^https:\/\/wa\.me\/\?text=/);
    expect(within(card).queryByTestId("save-pdf")).toBeNull(); // no PDF button
    expect(within(card).queryByText(/PDF/i)).toBeNull();
  });

  it("says there was nothing to find instead of showing an empty list", () => {
    h.report.data = { sections: [section(1, [item("s1", "Summary line.", "patient_fact")]), section(2, [])] };
    render(<ReportMessage caseId="c1" lang="en" />);
    expect(screen.getByText("Nothing stood out in the reports you added.")).toBeTruthy();
    expect(screen.queryByTestId("finding-row")).toBeNull();
  });

  it("does not claim nothing was found when the review did not finish", () => {
    h.caseStatus = "partial";
    h.report.data = { sections: [section(1, [item("s1", "Summary line.", "patient_fact")]), section(2, [])] };
    render(<ReportMessage caseId="c1" lang="en" />);
    expect(screen.getByTestId("report-incomplete").textContent).toContain("did not fully finish");
    expect(screen.queryByText("Nothing stood out in the reports you added.")).toBeNull();
    h.caseStatus = "complete";
  });

  it("writes its own words in Hindi", () => {
    render(<ReportMessage caseId="c1" lang="hi" />);
    expect(screen.getByText("क्या मिला")).toBeTruthy();
    expect(screen.getAllByText("तथ्य").length).toBeGreaterThan(0);
    expect(screen.getByText("डॉक्टर से पूछने के लिए 2 सवाल")).toBeTruthy();
  });
});
