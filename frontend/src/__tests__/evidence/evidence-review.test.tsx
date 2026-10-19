// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { EvidenceReviewData } from "@/domain/types";

const mocks = vi.hoisted(() => ({
  getEvidenceReview: vi.fn(),
  getDocumentViewUrl: vi.fn(),
  reviewEvidenceItem: vi.fn(),
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...mocks, startReanalysis: vi.fn() } };
});
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn() }) }));

import { ApiError } from "@/lib/api";
import { EvidenceReview } from "@/components/case/evidence-review";

const fresh = { status: "unreviewed" as const, version: 0 };
function data(over: Partial<EvidenceReviewData["documents"][number]> = {}, state: EvidenceReviewData["state"] = "ok"): EvidenceReviewData {
  return {
    schemaVersion: "prescription-evidence.v1",
    caseId: "case-1",
    runId: "run-1",
    state,
    documents: [
      {
        documentId: "doc-1",
        state: "ok",
        detectorAvailable: true,
        notes: [{ kind: "ask_doctor_about_marked_line", annotationId: "mark_1", page: 1, text: "A line on your prescription appears marked. Ask your doctor whether it still applies." }],
        pages: [
          {
            page: 1,
            width: 1200,
            height: 1600,
            lines: [
              { id: "ocr_1_0", text: "Tab Amoxicillin 500 mg TDS x 5 days", box: { x: 0.1, y: 0.2, width: 0.5, height: 0.04 }, clarity: "clear", review: fresh, markIds: ["mark_1"] },
              { id: "ocr_1_1", text: "Tab Pantoprazole 40 mg OD", box: { x: 0.1, y: 0.3, width: 0.4, height: 0.04 }, clarity: "not_fully_clear", review: fresh, markIds: [] },
            ],
            marks: [
              { id: "mark_1", markType: "strike_through", box: { x: 0.1, y: 0.21, width: 0.5, height: 0.01 }, clarity: "not_fully_clear", detector: "d", detectorVersion: "v1", lineId: "ocr_1_0", association: "assigned", review: fresh },
            ],
          },
        ],
        ...over,
      },
    ],
  };
}

beforeEach(() => {
  mocks.getEvidenceReview.mockReset().mockResolvedValue(data());
  mocks.getDocumentViewUrl.mockReset().mockResolvedValue("https://signed.example/page.jpg");
  mocks.reviewEvidenceItem.mockReset();
});
afterEach(cleanup);

const open = async (id: string) => {
  const overlay = await screen.findByTestId(`overlay-${id}`);
  await userEvent.click(overlay);
  return overlay;
};

describe("EvidenceReview (real API data)", () => {
  it("shows loading, then the page with an overlay for every line and marking", async () => {
    render(<EvidenceReview caseId="case-1" />);
    expect(mocks.getEvidenceReview).toHaveBeenCalledWith("case-1");
    expect(await screen.findByTestId("overlay-ocr_1_0")).toBeTruthy();
    expect(screen.getByTestId("overlay-ocr_1_1")).toBeTruthy();
    expect(screen.getByTestId("overlay-mark_1")).toBeTruthy();
    await waitFor(() => expect(screen.getByAltText("Prescription page 1").getAttribute("src")).toBe("https://signed.example/page.jpg"));
  });

  it("positions overlays as percentages of the picture, the same at any container size", async () => {
    render(<EvidenceReview caseId="case-1" />);
    const box = await screen.findByTestId("overlay-ocr_1_0");
    for (const width of ["390px", "1100px"]) {
      (screen.getByTestId("evidence-page") as HTMLElement).style.width = width;
      expect(box.style.left).toBe("10%");
      expect(box.style.top).toBe("20%");
      expect(box.style.width).toBe("50%");
    }
    expect((screen.getByTestId("evidence-page") as HTMLElement).style.aspectRatio.replace(/\s/g, "")).toBe("1200/1600");
  });

  it("gives every overlay an accessible name with its clarity and status, and shows no raw score or technical text", async () => {
    const { container } = render(<EvidenceReview caseId="case-1" />);
    const overlay = await screen.findByTestId("overlay-ocr_1_1");
    expect(overlay.getAttribute("aria-label")).toBe("Printed line: Tab Pantoprazole 40 mg OD. Not fully clear. Not reviewed yet.");
    expect(screen.getByTestId("overlay-mark_1").getAttribute("aria-label")).toMatch(/^Marking seen on the page: Line through text\. Not fully clear\. Not reviewed yet\.$/);
    expect(container.textContent).not.toMatch(/\b0\.\d+\b|confidence|detector|pillow|schema|undefined|null/i);
  });

  it("moves between overlays with the arrow keys", async () => {
    render(<EvidenceReview caseId="case-1" />);
    const first = await screen.findByTestId("overlay-ocr_1_0");
    first.focus();
    fireEvent.keyDown(first, { key: "ArrowRight" });
    expect(document.activeElement).toBe(screen.getByTestId("overlay-ocr_1_1"));
    fireEvent.keyDown(document.activeElement as Element, { key: "ArrowLeft" });
    expect(document.activeElement).toBe(first);
  });

  it("a marking is labelled as a marking seen on the page, never as something the patient did", async () => {
    render(<EvidenceReview caseId="case-1" />);
    await open("mark_1");
    const panel = screen.getByTestId("evidence-panel");
    expect(within(panel).getByText(/Marking seen on the page · Line through text/)).toBeTruthy();
    expect(within(panel).getByText(/cannot show that a medicine was started, stopped, taken, prescribed or changed/)).toBeTruthy();
    expect(within(panel).getByText(/Next to this line: Tab Amoxicillin/)).toBeTruthy();
    expect(screen.getByText(/Ask your doctor whether it still applies/)).toBeTruthy();
  });

  it("confirm: shows the decision at once and sends the version it last saw", async () => {
    mocks.reviewEvidenceItem.mockResolvedValue({ itemId: "ocr_1_1", itemKind: "line", review: { status: "confirmed", version: 1 } });
    render(<EvidenceReview caseId="case-1" />);
    await open("ocr_1_1");
    await userEvent.click(screen.getByRole("button", { name: /This line is read correctly/ }));
    expect(mocks.reviewEvidenceItem).toHaveBeenCalledWith("case-1", "doc-1", "ocr_1_1", { itemKind: "line", action: "confirm", expectedVersion: 0, corrected: undefined });
    await waitFor(() => expect(screen.getByTestId("evidence-status").textContent).toBe("Confirmed"));
  });

  it("reject and a failed save roll back with a calm message (no technical text)", async () => {
    mocks.reviewEvidenceItem.mockRejectedValue(new ApiError(500, "INTERNAL_ERROR", "stack trace here", "req_1"));
    render(<EvidenceReview caseId="case-1" />);
    await open("ocr_1_0");
    await userEvent.click(screen.getByRole("button", { name: /This is not a prescription line/ }));
    const problem = await screen.findByTestId("evidence-problem");
    expect(problem.textContent).toBe("We couldn’t save that just now. Please try again.");
    expect(screen.getByTestId("evidence-status").textContent).toBe("Not reviewed yet");
    expect(screen.queryByText(/stack trace|INTERNAL_ERROR|req_1/)).toBeNull();
    // the buttons are usable again
    expect((screen.getByRole("button", { name: /This is not a prescription line/ }) as HTMLButtonElement).disabled).toBe(false);
  });

  it("a conflict refreshes the data and says the item was updated elsewhere", async () => {
    mocks.reviewEvidenceItem.mockRejectedValue(new ApiError(409, "EVIDENCE_REVIEW_CONFLICT", "changed", "req_1", { current_version: 2 }));
    render(<EvidenceReview caseId="case-1" />);
    await open("ocr_1_0");
    const before = mocks.getEvidenceReview.mock.calls.length;
    await userEvent.click(screen.getByRole("button", { name: /This line is read correctly/ }));
    expect((await screen.findByTestId("evidence-problem")).textContent).toMatch(/updated somewhere else/);
    await waitFor(() => expect(mocks.getEvidenceReview.mock.calls.length).toBeGreaterThan(before));
  });

  it("cannot be submitted twice while the first request is still running", async () => {
    let finish: (v: unknown) => void = () => undefined;
    mocks.reviewEvidenceItem.mockReturnValue(new Promise((r) => (finish = r)));
    render(<EvidenceReview caseId="case-1" />);
    await open("ocr_1_0");
    const confirm = screen.getByRole("button", { name: /This line is read correctly/ });
    await userEvent.click(confirm);
    expect((confirm as HTMLButtonElement).disabled).toBe(true);
    await userEvent.click(confirm);
    expect(mocks.reviewEvidenceItem).toHaveBeenCalledTimes(1);
    finish({ itemId: "ocr_1_0", itemKind: "line", review: { status: "confirmed", version: 1 } });
    await waitFor(() => expect((confirm as HTMLButtonElement).disabled).toBe(false));
  });

  it("correct: typed fields only, validated before anything is sent, then saved", async () => {
    mocks.reviewEvidenceItem.mockResolvedValue({ itemId: "ocr_1_0", itemKind: "line", review: { status: "corrected", version: 1, corrected: { medicine_name: "Amoxicillin", frequency: "BD" } } });
    render(<EvidenceReview caseId="case-1" />);
    await open("ocr_1_0");
    await userEvent.click(screen.getByRole("button", { name: "Correct" }));
    await userEvent.click(screen.getByRole("button", { name: "Save correction" }));
    expect((await screen.findAllByRole("alert")).length).toBeGreaterThan(0);
    expect(mocks.reviewEvidenceItem).not.toHaveBeenCalled();
    await userEvent.type(screen.getByLabelText("Medicine name"), "Amoxicillin");
    await userEvent.type(screen.getByLabelText(/How often/), "BD");
    await userEvent.type(screen.getByLabelText("Number of days"), "5");
    await userEvent.click(screen.getByRole("button", { name: "Save correction" }));
    await waitFor(() => expect(mocks.reviewEvidenceItem).toHaveBeenCalled());
    expect(mocks.reviewEvidenceItem.mock.calls[0][3]).toMatchObject({ itemKind: "line", action: "correct", expectedVersion: 0, corrected: { medicine_name: "Amoxicillin", frequency: "BD", duration_days: 5 } });
    expect(await screen.findByText(/used the next time you re-analyse/)).toBeTruthy();
    expect(screen.getByRole("button", { name: "Re-analyse with my corrections" })).toBeTruthy();
  });

  it("a marking can only be re-typed, and a correction never offers medicine fields for it", async () => {
    mocks.reviewEvidenceItem.mockResolvedValue({ itemId: "mark_1", itemKind: "mark", review: { status: "corrected", version: 1, corrected: { annotation_type: "circle" } } });
    render(<EvidenceReview caseId="case-1" />);
    await open("mark_1");
    await userEvent.click(screen.getByRole("button", { name: "Correct" }));
    expect(screen.queryByLabelText("Medicine name")).toBeNull();
    await userEvent.selectOptions(screen.getByLabelText("What kind of marking is it?"), "circle");
    await userEvent.click(screen.getByRole("button", { name: "Save correction" }));
    await waitFor(() => expect(mocks.reviewEvidenceItem.mock.calls[0][3]).toMatchObject({ itemKind: "mark", action: "correct", corrected: { annotation_type: "circle" } }));
    expect(screen.queryByText(/used the next time you re-analyse/)).toBeNull(); // a marking never changes the report
  });
});

describe("EvidenceReview states", () => {
  it("no prescription: says so", async () => {
    mocks.getEvidenceReview.mockResolvedValue({ schemaVersion: "prescription-evidence.v1", caseId: "case-1", state: "not_present", documents: [] });
    render(<EvidenceReview caseId="case-1" />);
    expect((await screen.findByTestId("evidence-none")).textContent).toBe("No prescription found in your documents.");
  });

  it("unreadable page: names the fix, shows no overlay", async () => {
    mocks.getEvidenceReview.mockResolvedValue(data({ state: "unreadable", reasonCode: "image_quality_poor", pages: [], notes: [] }, "unreadable"));
    render(<EvidenceReview caseId="case-1" />);
    expect((await screen.findByTestId("evidence-message")).textContent).toMatch(/clearer one.*more light.*four edges/);
    expect(screen.queryByTestId("evidence-page")).toBeNull();
  });

  it("detector unavailable: neutral text and the printed lines stay", async () => {
    const base = data();
    mocks.getEvidenceReview.mockResolvedValue({ ...base, state: "detector_unavailable", documents: [{ ...base.documents[0], state: "detector_unavailable", detectorAvailable: false, notes: [], pages: [{ ...base.documents[0].pages[0], marks: [] }] }] });
    render(<EvidenceReview caseId="case-1" />);
    expect((await screen.findByTestId("evidence-message")).textContent).toMatch(/could not check this page for markings this time/);
    expect(screen.getByTestId("overlay-ocr_1_0")).toBeTruthy();
    expect(screen.queryByTestId("overlay-mark_1")).toBeNull();
    expect(screen.queryByText(/error|failed|exception/i)).toBeNull();
  });

  it("partial results: low confidence says parts were not fully clear", async () => {
    mocks.getEvidenceReview.mockResolvedValue(data({ state: "low_confidence" }, "low_confidence"));
    render(<EvidenceReview caseId="case-1" />);
    expect((await screen.findByTestId("evidence-message")).textContent).toMatch(/not fully clear/);
    expect(screen.getByTestId("overlay-ocr_1_0")).toBeTruthy();
  });

  it("the page picture failing to load shows a fallback with a retry", async () => {
    mocks.getDocumentViewUrl.mockRejectedValueOnce(new Error("offline")).mockResolvedValue("https://signed.example/again.jpg");
    render(<EvidenceReview caseId="case-1" />);
    expect(await screen.findByText("The page picture could not be shown.")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: "Show it again" }));
    await waitFor(() => expect(screen.getByAltText("Prescription page 1").getAttribute("src")).toBe("https://signed.example/again.jpg"));
  });

  it("the data failing to load is a calm retry, not an error code", async () => {
    mocks.getEvidenceReview.mockRejectedValueOnce(new Error("network")).mockResolvedValue(data());
    render(<EvidenceReview caseId="case-1" />);
    expect(await screen.findByText("We couldn’t load this just now.")).toBeTruthy();
    await userEvent.click(screen.getByRole("button", { name: /try again/i }));
    expect(await screen.findByTestId("overlay-ocr_1_0")).toBeTruthy();
  });
});
