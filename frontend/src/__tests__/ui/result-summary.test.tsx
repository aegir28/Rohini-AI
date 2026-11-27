// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";
import type { PatientReport } from "@/domain/types";

vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));
vi.mock("@/components/report/reanalyse", () => ({ ReanalyseButton: () => <button type="button">Re-analyse</button> }));
vi.mock("@/components/report/listen-button", () => ({ ListenButton: () => <button type="button">Listen</button> }));

import { bookDoctorHref } from "@/components/report/book-doctor-button";
import { ResultSummary, ResultTools } from "@/components/report/result-summary";

afterEach(cleanup);

const REPORT = {
  sections: [
    { number: 1, type: "bullets", items: [{ id: "s", kind: "patient_fact", text: "Your blood sugar is above range.", evidenceIds: [] }] },
    { number: 9, type: "bullets", items: [{ id: "q1", kind: "patient_fact", text: "Is my medicine enough?", evidenceIds: [] }] },
  ],
} as unknown as PatientReport;

describe("the Result screen's main view", () => {
  it("shows the summary, the top questions and ONE Book button, and nothing else", () => {
    render(<ResultSummary report={REPORT} caseId="c1" runId="r1" />);
    expect(screen.getByTestId("top-questions").textContent).toContain("Is my medicine enough?");
    const book = screen.getAllByTestId("book-doctor");
    expect(book).toHaveLength(1);
    expect(book[0]!.getAttribute("href")).toBe("/nearby/?case=c1&run=r1");
    expect(screen.queryAllByRole("button")).toHaveLength(0); // Share, Listen and Re-analyse are not here
    expect(screen.getAllByRole("link")).toHaveLength(1);
  });

  it("keeps Share, Listen and Re-analyse for the More details area", () => {
    render(<ResultTools report={REPORT} caseId="c1" />);
    expect(screen.getAllByRole("button").map((b) => b.textContent)).toEqual(expect.arrayContaining(["Listen", "Re-analyse"]));
  });

  it("points the one Book button at the existing flow, from one function", () => {
    expect(bookDoctorHref("c 1", "r/1")).toBe("/nearby/?case=c%201&run=r%2F1");
    expect(bookDoctorHref("c1")).toBe("/nearby/");
  });
});
