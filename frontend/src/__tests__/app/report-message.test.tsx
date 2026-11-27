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

describe("the report as a message: one simple result", () => {
  it("has ONE Book button, with the case and its run, right under the questions", () => {
    render(<ReportMessage caseId="c1" lang="en" />);
    const buttons = screen.getAllByTestId("book-doctor");
    expect(buttons).toHaveLength(1);
    expect(buttons[0]!.getAttribute("href")).toBe("/nearby/?case=c1&run=run-9");
    expect(buttons[0]!.textContent).toContain("Book another doctor");
    const text = screen.getByTestId("report-message").textContent ?? "";
    expect(text.indexOf("Book another doctor")).toBeGreaterThan(text.indexOf("questions to ask your doctor"));
    expect(screen.queryByText(/Send this to a clinic/)).toBeNull();
  });

  it("still shows the Book button when the case has no run (the case is just not attached)", () => {
    h.runId = undefined;
    render(<ReportMessage caseId="c1" lang="en" />);
    expect(screen.getByTestId("book-doctor").getAttribute("href")).toBe("/nearby/");
  });

  it("says it in Hindi and Hinglish too", () => {
    const { unmount } = render(<ReportMessage caseId="c1" lang="hi" />);
    expect(screen.getByTestId("book-doctor").textContent).toContain("डॉक्टर");
    unmount();
    render(<ReportMessage caseId="c1" lang="hinglish" />);
    expect(screen.getByTestId("book-doctor").textContent).toContain("Doosre doctor");
  });

  it("opens with the summary and the top questions only; everything else is behind a closed More details", () => {
    render(<ReportMessage caseId="c1" lang="en" />);
    const more = screen.getByTestId("more-details") as HTMLDetailsElement;
    expect(more.open).toBe(false);
    expect(more.querySelector("summary")?.textContent).toBe("More details");
    // The findings and the Full report button are inside it, not on the main screen.
    expect(more.contains(screen.getAllByTestId("finding-row")[0]!)).toBe(true);
    expect(more.contains(screen.getByRole("link", { name: /Open the full report/ }))).toBe(true);
    const root = screen.getByTestId("report-message");
    const order = ["Your blood count shows", "2 questions to ask your doctor", "Book another doctor", "More details"].map((x) => (root.textContent ?? "").indexOf(x));
    expect(order.every((n) => n >= 0)).toBe(true);
    expect([...order].sort((x, y) => x - y)).toEqual(order);
  });

  it("shows only the top three questions on the main screen", () => {
    h.questions.data = [4, 3, 2, 1, 5].map((p) => ({ id: `q${p}`, text: `Question ${p}?`, priority: p }));
    render(<ReportMessage caseId="c1" lang="en" />);
    const items = within(screen.getByTestId("questions-card")).getAllByRole("listitem").map((li) => li.textContent);
    expect(items).toEqual(["Question 1?", "Question 2?", "Question 3?"]);
  });

  it("keeps the findings list short (three) and says how many more the full report has", () => {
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

  it("carries one short not-a-doctor line and no WhatsApp", () => {
    render(<ReportMessage caseId="c1" lang="en" />);
    const line = screen.getByTestId("not-a-doctor").textContent ?? "";
    expect(line).toContain("not a doctor");
    expect(line.length).toBeLessThan(90);
    expect(screen.queryByText(/WhatsApp/i)).toBeNull();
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

  it("lists the questions most important first and can copy them", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
    render(<ReportMessage caseId="c1" lang="en" />);
    const card = screen.getByTestId("questions-card");
    const items = within(card).getAllByRole("listitem").map((li) => li.textContent);
    expect(items).toEqual(["Do I need a chest X-ray now?", "Is a sputum test needed?"]);
    await userEvent.click(within(card).getByRole("button", { name: "Copy" }));
    expect(writeText).toHaveBeenCalledWith("Questions for my doctor\n\n1. Do I need a chest X-ray now?\n2. Is a sputum test needed?");
    expect(await within(card).findByRole("button", { name: "Copied" })).toBeTruthy();
    expect(within(card).queryByRole("link", { name: /WhatsApp/ })).toBeNull();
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
