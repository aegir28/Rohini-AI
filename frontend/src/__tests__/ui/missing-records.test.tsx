// @vitest-environment jsdom
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, describe, expect, it, vi } from "vitest";
import { Dashboard } from "@/components/dashboard/dashboard";
import { CaseReportSchema, type CaseReport } from "@/domain/case-report";
import sample from "@/mocks/scenarios/case-report-acc001.json";

afterEach(cleanup);

const base = CaseReportSchema.parse(sample) as CaseReport;
const withRequests: CaseReport = {
  ...base,
  record_requests: [
    { text: { en: "The written report of the chest X-ray", simple: "The written report of the chest X-ray", hi: "छाती के एक्स-रे की लिखी रिपोर्ट", hinglish: "Chhaati ke X-ray ki likhi report", translated: true }, kind: "report", evidence: ["img_1"] },
    { text: { en: "The result of the HbA1c test", simple: "The result of the HbA1c test", hi: "HbA1c जाँच का नतीजा", hinglish: "HbA1c jaanch ka nateeja", translated: true }, kind: "result", evidence: ["g_1"] },
  ],
};

describe("MissingRecords on the case dashboard", () => {
  it("is not shown when the report has nothing to collect", () => {
    render(<Dashboard report={base} caseId="case-1234567890" />);
    expect(screen.queryByText("Records worth collecting")).toBeNull();
  });

  it("lists each record once, with a heading and the copy action, when the report has record requests", () => {
    render(<Dashboard report={withRequests} caseId="case-1234567890" />);
    expect(screen.getByRole("heading", { name: "Records worth collecting" })).toBeTruthy();
    expect(screen.getByText("The written report of the chest X-ray")).toBeTruthy();
    expect(screen.getByText("The result of the HbA1c test")).toBeTruthy();
    expect(screen.getByText(/Having these with you can help/)).toBeTruthy();
  });

  it("never names a diagnosis or gives advice in this card", () => {
    render(<Dashboard report={withRequests} caseId="case-1234567890" />);
    const card = screen.getByTestId("record-requests");
    expect(card.textContent ?? "").not.toMatch(/diagnos|you should|stop taking|start taking/i);
  });

  it("copies the whole list as plain numbered lines", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined);
    Object.assign(navigator, { clipboard: { writeText } });
    render(<Dashboard report={withRequests} caseId="case-1234567890" />);
    const card = screen.getByTestId("record-requests");
    await userEvent.click(within(card).getByRole("button", { name: /Copy|Share/ }));
    expect(writeText).toHaveBeenCalledWith("1. The written report of the chest X-ray\n2. The result of the HbA1c test");
  });

  it("reads the Hindi wording in a Hindi case", () => {
    render(<Dashboard report={{ ...withRequests, lang: "hi" }} caseId="case-1234567890" />);
    expect(screen.getByText("छाती के एक्स-रे की लिखी रिपोर्ट")).toBeTruthy();
  });
});
