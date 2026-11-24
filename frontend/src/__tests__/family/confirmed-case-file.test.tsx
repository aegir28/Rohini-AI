// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { ApiError } from "@/lib/api";
import { decodeCaseFacts, decodeFactReview, encodeFactAnswer } from "@/lib/api/http/case-share";
import { en } from "@/i18n/en";
import { hi } from "@/i18n/hi";
import { setLocale } from "@/i18n";

const m = vi.hoisted(() => ({
  listSharedCaseFacts: vi.fn(),
  answerSharedCaseFact: vi.fn(),
  confirmSharedCaseOverall: vi.fn(),
  getCaseFactReview: vi.fn(),
}));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});

import { DoctorFactsCard } from "@/components/report/doctor-facts-card";
import { DoctorReviewLine } from "@/components/report/doctor-review-line";

const FACTS = {
  facts: [
    { key: "medicine_0123456789", kind: "medicine", label: "Metformin 500 mg tablet" },
    { key: "result_abcdefabcd", kind: "result", label: "HbA1c 7.9 % (4-5.6), 12 Mar 2026" },
  ],
  overall: false,
};

beforeEach(() => {
  Object.values(m).forEach((fn) => fn.mockReset());
  setLocale("en");
});
afterEach(() => {
  cleanup();
  setLocale("en");
});

describe("wire decoding", () => {
  it("decodes facts, defaulting overall to false, and rejects a stray key", () => {
    expect(decodeCaseFacts({ facts: [{ key: "a_0123456789", kind: "date", label: "12 Mar 2026" }] }).overall).toBe(false);
    expect(() => decodeCaseFacts({ facts: [], overall: false, extra: 1 })).toThrow();
    expect(() => decodeCaseFacts({ facts: [{ key: "k", kind: "diagnosis_guess", label: "x" }] })).toThrow();
  });

  it("decodes the patient's review into camelCase", () => {
    const r = decodeFactReview({ reviewed_at: "2026-11-21T00:00:00Z", confirmed: 2, corrected: 1, not_sure: 0, corrected_facts: [{ key: "k", kind: "medicine", label: "A", correction: "B" }] });
    expect(r).toMatchObject({ confirmed: 2, corrected: 1, notSure: 0 });
    expect(r.correctedFacts[0].correction).toBe("B");
  });

  it("sends a correction only with the corrected state, trimmed", () => {
    expect(encodeFactAnswer({ state: "corrected", correction: "  850 mg " })).toEqual({ state: "corrected", correction: "850 mg" });
    expect(encodeFactAnswer({ state: "confirmed", correction: "ignored" })).toEqual({ state: "confirmed" });
  });
});

describe("DoctorFactsCard", () => {
  it("renders nothing when the feature is off or the link is gone (the server answers 404)", async () => {
    m.listSharedCaseFacts.mockRejectedValue(new ApiError(404, "NOT_FOUND", "no", "r"));
    const { container } = render(<DoctorFactsCard token="tok" />);
    await waitFor(() => expect(m.listSharedCaseFacts).toHaveBeenCalledWith("tok"));
    expect(container.innerHTML).toBe("");
  });

  it("shows the facts with three states each and one overall button, and no link", async () => {
    m.listSharedCaseFacts.mockResolvedValue(decodeCaseFacts({ ...{ facts: FACTS.facts }, overall: false }));
    const { container } = render(<DoctorFactsCard token="tok" />);
    const row = await screen.findByTestId("fact-medicine_0123456789");
    expect(within(row).getByText("Metformin 500 mg tablet")).toBeTruthy();
    for (const name of ["Confirmed", "Corrected", "Not sure"]) expect(within(row).getByRole("button", { name })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Looks right overall" })).toBeTruthy();
    expect(container.querySelectorAll("a")).toHaveLength(0); // no source links, chips or click-throughs
    expect(container.textContent).not.toMatch(/possible|diagnos(is|e)s? of|you should take/i);
  });

  it("confirms a fact with one tap", async () => {
    m.listSharedCaseFacts.mockResolvedValue(FACTS);
    m.answerSharedCaseFact.mockResolvedValue(undefined);
    render(<DoctorFactsCard token="tok" />);
    const row = await screen.findByTestId("fact-medicine_0123456789");
    await userEvent.click(within(row).getByRole("button", { name: "Confirmed" }));
    await waitFor(() => expect(m.answerSharedCaseFact).toHaveBeenCalledWith("tok", "medicine_0123456789", { state: "confirmed", correction: undefined }));
    await waitFor(() => expect(within(row).getByRole("button", { name: "Confirmed" }).getAttribute("aria-pressed")).toBe("true"));
  });

  it("needs a typed correction before saving a corrected fact", async () => {
    m.listSharedCaseFacts.mockResolvedValue(FACTS);
    m.answerSharedCaseFact.mockResolvedValue(undefined);
    render(<DoctorFactsCard token="tok" />);
    const row = await screen.findByTestId("fact-medicine_0123456789");
    await userEvent.click(within(row).getByRole("button", { name: "Corrected" }));
    expect((within(row).getByRole("button", { name: "Save correction" }) as HTMLButtonElement).disabled).toBe(true);
    expect(m.answerSharedCaseFact).not.toHaveBeenCalled();
    await userEvent.type(within(row).getByLabelText("What it should say"), "Metformin 850 mg");
    await userEvent.click(within(row).getByRole("button", { name: "Save correction" }));
    await waitFor(() => expect(m.answerSharedCaseFact).toHaveBeenCalledWith("tok", "medicine_0123456789", { state: "corrected", correction: "Metformin 850 mg" }));
    expect(await within(row).findByText(/Corrected: Metformin 850 mg/)).toBeTruthy();
  });

  it("marks a fact not sure", async () => {
    m.listSharedCaseFacts.mockResolvedValue(FACTS);
    m.answerSharedCaseFact.mockResolvedValue(undefined);
    render(<DoctorFactsCard token="tok" />);
    const row = await screen.findByTestId("fact-result_abcdefabcd");
    await userEvent.click(within(row).getByRole("button", { name: "Not sure" }));
    await waitFor(() => expect(m.answerSharedCaseFact).toHaveBeenCalledWith("tok", "result_abcdefabcd", { state: "not_sure", correction: undefined }));
  });

  it("'Looks right overall' calls the server once and then shows thanks", async () => {
    m.listSharedCaseFacts.mockResolvedValueOnce(FACTS).mockResolvedValueOnce({ ...FACTS, overall: true });
    m.confirmSharedCaseOverall.mockResolvedValue(undefined);
    render(<DoctorFactsCard token="tok" />);
    await userEvent.click(await screen.findByRole("button", { name: "Looks right overall" }));
    expect(await screen.findByText(en["cfile.overallDone"])).toBeTruthy();
    expect(m.confirmSharedCaseOverall).toHaveBeenCalledTimes(1);
  });

  it("says so when a tap could not be saved", async () => {
    m.listSharedCaseFacts.mockResolvedValue(FACTS);
    m.answerSharedCaseFact.mockRejectedValue(new Error("boom"));
    render(<DoctorFactsCard token="tok" />);
    const row = await screen.findByTestId("fact-medicine_0123456789");
    await userEvent.click(within(row).getByRole("button", { name: "Confirmed" }));
    expect((await screen.findByRole("alert")).textContent).toContain(en["cfile.error"]);
  });

  it("switches to Hindi", async () => {
    m.listSharedCaseFacts.mockResolvedValue(FACTS);
    render(<DoctorFactsCard token="tok" />);
    await screen.findByTestId("fact-medicine_0123456789");
    await userEvent.click(screen.getByRole("button", { name: "हिन्दी" }));
    expect(await screen.findByRole("heading", { name: hi["cfile.title"] })).toBeTruthy();
    expect(screen.getAllByRole("button", { name: hi["cfile.confirmed"] }).length).toBeGreaterThan(0);
  });
});

describe("DoctorReviewLine (the patient's own case)", () => {
  it("shows nothing when there is no review", async () => {
    m.getCaseFactReview.mockRejectedValue(new ApiError(404, "NOT_FOUND", "no", "r"));
    const { container } = render(<DoctorReviewLine caseId="case-1" />);
    await waitFor(() => expect(m.getCaseFactReview).toHaveBeenCalledWith("case-1"));
    expect(container.innerHTML).toBe("");
  });

  it("shows the plain line with counts, and corrected values beside the unchanged report text", async () => {
    m.getCaseFactReview.mockResolvedValue(
      decodeFactReview({ reviewed_at: "2026-11-21T09:00:00Z", confirmed: 3, corrected: 1, not_sure: 0, corrected_facts: [{ key: "medicine_0123456789", kind: "medicine", label: "Metformin 500 mg tablet", correction: "Metformin 850 mg" }] }),
    );
    render(<DoctorReviewLine caseId="case-1" />);
    expect(await screen.findByText(/Your doctor reviewed these facts on 21 Nov 2026: 3 confirmed, 1 corrected\./)).toBeTruthy();
    expect(screen.getByText("The report said: Metformin 500 mg tablet")).toBeTruthy();
    expect(screen.getByText("Corrected by your doctor: Metformin 850 mg")).toBeTruthy();
    expect(screen.getByText(en["cfile.patient.unchanged"])).toBeTruthy();
  });

  it("mentions 'not sure' only when there is one", async () => {
    m.getCaseFactReview.mockResolvedValue(decodeFactReview({ reviewed_at: "2026-11-21T09:00:00Z", confirmed: 1, corrected: 0, not_sure: 2, corrected_facts: [] }));
    render(<DoctorReviewLine caseId="case-1" />);
    expect(await screen.findByText(/1 confirmed, 0 corrected, 2 not sure\./)).toBeTruthy();
  });

  it("speaks Hindi when the locale is Hindi", async () => {
    setLocale("hi");
    m.getCaseFactReview.mockResolvedValue(decodeFactReview({ reviewed_at: "2026-11-21T09:00:00Z", confirmed: 2, corrected: 0, not_sure: 0, corrected_facts: [] }));
    render(<DoctorReviewLine caseId="case-1" />);
    expect(await screen.findByText(/आपके डॉक्टर ने .* को इन तथ्यों को देखा: 2 सही, 0 सुधारे गए/)).toBeTruthy();
  });
});

describe("wording rules", () => {
  it("never calls Rohini AI a doctor, never offers a diagnosis or advice, in either language", () => {
    for (const [k, v] of Object.entries({ ...en, ...hi })) {
      if (!k.startsWith("cfile.")) continue;
      expect(v, k).not.toMatch(/AI (is|as) (a )?doctor|AI doctor/i);
    }
    expect(en["cfile.intro"]).toMatch(/not a doctor/);
  });
});
