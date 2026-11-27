// @vitest-environment jsdom
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const m = vi.hoisted(() => ({ getNearbyPartners: vi.fn(), listPeople: vi.fn(), listCases: vi.fn() }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { ...m } };
});
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: vi.fn(), replace: vi.fn() }), useSearchParams: () => new URLSearchParams() }));

import { BookDoctorButton } from "@/components/report/book-doctor-button";
import { BookFlow } from "@/components/visit/book-flow";
import { ApiError } from "@/lib/api";
import { visitApi } from "@/lib/api/visit-patient";
import { mockVisit } from "@/mocks/visit-patient-mock";

const partner = (id: string, code: string, label: string, km: number, extra: Record<string, unknown> = {}) => ({ id, code, label, kind: "clinic" as const, city: "Indore", specialty: "General", featured: false, distanceKm: km, ...extra });
const PARTNERS = [
  partner("far", "FARCLINIC", "Far Clinic", 9, { featured: true }),
  partner("near", "NEARCLINIC", "Near Clinic", 1.2),
  partner("noslot", "NOSLOTCLINIC", "Closed Clinic", 0.5),
  partner("lab", "LABCODE", "A Lab", 0.1, { kind: "lab" as const }),
];
const person = (id: string, name: string, isSelf: boolean, ageYears: number, sex: "F" | "M" | "X" = "F") => ({ id, displayName: name, relation: isSelf ? "self" : "child", isSelf, createdAt: "2026-01-01T00:00:00Z", sex, ageYears });

let taps = 0;
const user = () => userEvent.setup();

beforeEach(() => {
  taps = 0;
  mockVisit.reset();
  window.localStorage.clear();
  window.sessionStorage.clear();
  window.localStorage.setItem("rohini.visit.city.v1", "indore");
  m.getNearbyPartners.mockReset().mockResolvedValue(PARTNERS);
  m.listPeople.mockReset().mockResolvedValue({ people: [person("me", "Asha K", true, 41)], maxOthers: 5, slotsLeft: 5 });
  m.listCases.mockReset().mockResolvedValue([]);
});
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.restoreAllMocks();
});

async function chooseNearest() {
  await screen.findAllByTestId("doctor-row");
  // the list settles once every clinic has said whether it has free time
  await waitFor(() => {
    const rows = screen.getAllByTestId("doctor-row") as HTMLButtonElement[];
    expect(rows).toHaveLength(2);
    expect(rows.every((r) => !r.disabled)).toBe(true);
  });
  return screen.getAllByTestId("doctor-row");
}

describe("the happy path from the result screen", () => {
  it("takes at most 4 taps from the result screen to Request sent when a slot is preselected", async () => {
    vi.stubEnv("NEXT_PUBLIC_VISIT_FLOW_ENABLED", "true");
    const u = user();
    // Tap 1: the one Book button on the result screen (its link is the new flow, carrying the case and run).
    render(<BookDoctorButton caseId="case-1" runId="run-1" lang="en" />);
    const href = screen.getByTestId("book-doctor").getAttribute("href")!;
    expect(href).toMatch(/^\/book\/?\?case=case-1&run=run-1$/);
    taps += 1;
    cleanup();

    const q = new URL(href, "http://x").searchParams;
    render(<BookFlow caseId={q.get("case")!} runId={q.get("run")!} />);
    const rows = await chooseNearest();
    taps += 1; // tap 2: the nearest doctor (its next free time is already preselected)
    await u.click(rows[0]!);
    const send = (await screen.findByTestId("send-request")) as HTMLButtonElement;
    expect(send.disabled).toBe(true); // nothing is sent without the tick
    taps += 1; // tap 3: the one agree tick
    await u.click(screen.getByTestId("agree-tick"));
    expect(send.disabled).toBe(false);
    taps += 1; // tap 4: Send request
    await u.click(send);
    expect(await screen.findByTestId("request-sent")).toBeTruthy();
    expect(taps).toBeLessThanOrEqual(4);
    expect(mockVisit.bookings()).toHaveLength(1);
    expect(mockVisit.bookings()[0]!.status).toBe("requested");
  });
});

describe("doctor choice", () => {
  it("lists nearest first, with the next free time, never Featured or ratings, and leaves out a lab and a clinic with no free time", async () => {
    render(<BookFlow />);
    await screen.findAllByTestId("doctor-row");
    await waitFor(() => expect(screen.getAllByTestId("doctor-row")).toHaveLength(2));
    const rows = screen.getAllByTestId("doctor-row");
    expect(rows[0]!.textContent).toContain("Near Clinic");
    expect(rows[1]!.textContent).toContain("Far Clinic");
    expect(rows[0]!.textContent).toMatch(/Next free time: .*\d{1,2}:\d{2} (AM|PM)/);
    expect(rows[0]!.textContent).toContain("1.2 km away");
    expect(rows[0]!.textContent).toContain("General · Indore");
    const all = document.body.textContent ?? "";
    expect(all).not.toMatch(/featured|sponsored|partner badge|rating|stars/i);
    expect(all).not.toContain("A Lab");
    expect(all).not.toContain("Closed Clinic");
  });

  it("asks for location only when it is not known, and offers cities with no typing", async () => {
    window.localStorage.clear();
    const u = user();
    render(<BookFlow />);
    expect(await screen.findByTestId("location-card")).toBeTruthy();
    expect(m.getNearbyPartners).not.toHaveBeenCalled(); // nothing is looked up before a place is known
    // the person denies the phone's prompt: the city chips still work
    const geo = { getCurrentPosition: vi.fn((_ok: unknown, fail: () => void) => fail()) };
    Object.defineProperty(navigator, "geolocation", { value: geo, configurable: true });
    await u.click(screen.getByTestId("use-location"));
    expect(await screen.findByText(/Location is off/)).toBeTruthy();
    await u.click(screen.getAllByTestId("city-chip").find((b) => b.textContent === "Indore")!);
    await waitFor(() => expect(m.getNearbyPartners).toHaveBeenCalledTimes(1));
    expect(m.getNearbyPartners.mock.calls[0]![0]).toBeCloseTo(22.72, 1);
    expect(window.localStorage.getItem("rohini.visit.city.v1")).toBe("indore");
  });

  it("goes straight to the list when location is already allowed (no extra tap)", async () => {
    window.localStorage.clear();
    Object.defineProperty(navigator, "permissions", { value: { query: vi.fn().mockResolvedValue({ state: "granted" }) }, configurable: true });
    Object.defineProperty(navigator, "geolocation", { value: { getCurrentPosition: vi.fn((ok: (p: unknown) => void) => ok({ coords: { latitude: 22.7, longitude: 75.8 } })) }, configurable: true });
    render(<BookFlow />);
    await screen.findAllByTestId("doctor-row");
    expect(screen.queryByTestId("location-card")).toBeNull();
    Object.defineProperty(navigator, "permissions", { value: undefined, configurable: true });
  });
});

describe("time and consent, in the last step", () => {
  async function toTimeStep(props: { caseId?: string; runId?: string } = {}) {
    const u = user();
    render(<BookFlow {...props} />);
    const rows = await chooseNearest();
    await u.click(rows[0]!);
    await screen.findByTestId("time-step");
    return u;
  }

  it("preselects the clinic's next free slot and lets one tap change day or time", async () => {
    const u = await toTimeStep();
    const days = screen.getAllByTestId("day-chip");
    expect(days.length).toBeGreaterThan(1);
    expect(days[0]!.getAttribute("aria-pressed")).toBe("true");
    const times = screen.getAllByTestId("time-chip");
    expect(times[0]!.getAttribute("aria-pressed")).toBe("true");
    await u.click(times[2]!);
    expect(screen.getAllByTestId("time-chip")[2]!.getAttribute("aria-pressed")).toBe("true");
    await u.click(days[1]!);
    expect(screen.getAllByTestId("day-chip")[1]!.getAttribute("aria-pressed")).toBe("true");
    expect(screen.getAllByTestId("time-chip")[0]!.getAttribute("aria-pressed")).toBe("true");
  });

  it("keeps the consent card above the Send button, with stop-any-time wording and no payment or extra fields", async () => {
    await toTimeStep();
    const card = screen.getByTestId("consent-card");
    const send = screen.getByTestId("send-request");
    expect(card.compareDocumentPosition(send) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(card.textContent).toMatch(/stop sharing at any time/);
    expect(card.textContent).toMatch(/Nothing is paid here/);
    expect(document.querySelectorAll('input[type="text"], input[type="tel"], textarea')).toHaveLength(0);
    expect(document.body.textContent).toContain("Rohini AI is not a doctor");
  });

  it("shares the brief only when ticked, for the chosen days (default 30, longest 60), and sends case ids with it", async () => {
    const spy = vi.spyOn(visitApi, "createBooking");
    const u = await toTimeStep({ caseId: "case-1", runId: "run-1" });
    expect(await screen.findByTestId("brief-tick")).toBeTruthy();
    expect((screen.getByTestId("brief-tick") as HTMLInputElement).checked).toBe(true);
    const chips = screen.getAllByTestId("days-chip");
    expect(chips.map((c) => c.textContent)).toEqual(["7 days", "14 days", "30 days", "60 days"]);
    expect(chips[2]!.getAttribute("aria-pressed")).toBe("true");
    await u.click(chips[0]!);
    await u.click(screen.getByTestId("agree-tick"));
    await u.click(screen.getByTestId("send-request"));
    await screen.findByTestId("request-sent");
    const body = spy.mock.calls[0]![0];
    expect(body.share).toEqual({ brief: true, contact: false, days: 7 });
    expect(body).toMatchObject({ caseId: "case-1", runId: "run-1", consentVersion: "vf2.1", patient: { name: "Asha K", age: 41, sex: "female", bookedFor: "self" } });
    expect(body.patient.contact).toBeUndefined();
  });

  it("sends no brief and no case ids when the brief tick is cleared", async () => {
    const spy = vi.spyOn(visitApi, "createBooking");
    const u = await toTimeStep({ caseId: "case-1", runId: "run-1" });
    await u.click(await screen.findByTestId("brief-tick"));
    expect(screen.queryAllByTestId("days-chip")).toHaveLength(0);
    await u.click(screen.getByTestId("agree-tick"));
    await u.click(screen.getByTestId("send-request"));
    await screen.findByTestId("request-sent");
    const body = spy.mock.calls[0]![0];
    expect(body.share.brief).toBe(false);
    expect(body.caseId).toBeUndefined();
    expect(body.runId).toBeUndefined();
  });

  it("shows the brief preview inside the card, with name, age and sex locked as needed to book", async () => {
    const u = await toTimeStep({ caseId: "case-1", runId: "run-1" });
    const toggle = await screen.findByTestId("brief-details-toggle");
    await u.click(within(toggle).getByText("See what the doctor will see"));
    const preview = within(toggle).getByTestId("doctor-brief-preview");
    for (const f of ["name", "age", "sex"]) {
      const box = within(within(preview).getByTestId(`detail-${f}`)).getByRole("checkbox") as HTMLInputElement;
      expect(box.checked).toBe(true);
      expect(box.disabled).toBe(true);
    }
    expect(within(preview).queryByTestId("detail-phone")).toBeNull(); // no phone on the account: no extra field
  });

  it("booking for a child: shows the age and the parent or guardian line, and sends someone_else", async () => {
    m.listPeople.mockResolvedValue({ people: [person("me", "Asha K", true, 41), person("kid", "Ravi", false, 7, "M")], maxOthers: 5, slotsLeft: 4 });
    const spy = vi.spyOn(visitApi, "createBooking");
    const u = await toTimeStep();
    expect(screen.queryByTestId("child-note")).toBeNull();
    const chips = await screen.findAllByTestId("who-chip");
    expect(chips.map((c) => c.textContent)).toEqual(["Me · 41 years", "Ravi · 7 years"]);
    await u.click(chips[1]!);
    expect(screen.getByTestId("child-note").textContent).toBe("A parent or guardian must be the one booking for a child.");
    await u.click(screen.getByTestId("agree-tick"));
    await u.click(screen.getByTestId("send-request"));
    await screen.findByTestId("request-sent");
    expect(spy.mock.calls[0]![0].patient).toEqual({ name: "Ravi", age: 7, sex: "male", bookedFor: "someone_else" });
  });

  it("does not share the case's brief when booking for a different person than the case is about", async () => {
    m.listPeople.mockResolvedValue({ people: [person("me", "Asha K", true, 41), person("kid", "Ravi", false, 7, "M")], maxOthers: 5, slotsLeft: 4 });
    m.listCases.mockResolvedValue([{ id: "case-1", personId: "me", status: "complete", runId: "run-1" }]);
    const u = await toTimeStep({ caseId: "case-1", runId: "run-1" });
    expect(await screen.findByTestId("brief-tick")).toBeTruthy();
    await u.click((await screen.findAllByTestId("who-chip"))[1]!);
    expect(screen.queryByTestId("brief-tick")).toBeNull();
  });

  it("blocks sending when age or sex is missing for the person", async () => {
    m.listPeople.mockResolvedValue({ people: [{ ...person("me", "Asha K", true, 41), ageYears: undefined, dateOfBirth: undefined }], maxOthers: 5, slotsLeft: 5 });
    const u = await toTimeStep();
    expect(await screen.findByTestId("need-details")).toBeTruthy();
    await u.click(screen.getByTestId("agree-tick"));
    expect((screen.getByTestId("send-request") as HTMLButtonElement).disabled).toBe(true);
  });

  it("says plainly when the time was just taken, and sends nothing else", async () => {
    vi.spyOn(visitApi, "createBooking").mockRejectedValue(new ApiError(409, "CONFLICT", "x", "r", { reason: "slot_unavailable" }));
    const u = await toTimeStep();
    await u.click(screen.getByTestId("agree-tick"));
    await u.click(screen.getByTestId("send-request"));
    expect((await screen.findByTestId("send-error")).textContent).toMatch(/just taken/);
    expect(screen.queryByTestId("request-sent")).toBeNull();
  });

  it("names the refusals: 3 waiting, once per clinic", async () => {
    const spy = vi.spyOn(visitApi, "createBooking").mockRejectedValue(new ApiError(409, "CONFLICT", "x", "r", { reason: "too_many_pending" }));
    const u = await toTimeStep();
    await u.click(screen.getByTestId("agree-tick"));
    await u.click(screen.getByTestId("send-request"));
    expect((await screen.findByTestId("send-error")).textContent).toMatch(/3 requests waiting/);
    spy.mockRejectedValue(new ApiError(409, "CONFLICT", "x", "r", { reason: "already_requested_here" }));
    await u.click(screen.getByTestId("send-request"));
    await waitFor(() => expect(screen.getByTestId("send-error").textContent).toMatch(/already have a request with this clinic/));
  });
});

describe("after sending", () => {
  it("shows Request sent, then the waiting card with a one-tap cancel and the answer time", async () => {
    const u = user();
    render(<BookFlow />);
    await u.click((await chooseNearest())[0]!);
    await u.click(await screen.findByTestId("agree-tick"));
    await u.click(screen.getByTestId("send-request"));
    await screen.findByTestId("request-sent");
    const card = await screen.findByTestId("booking-card");
    expect(card.getAttribute("data-status")).toBe("requested");
    expect(within(card).getByTestId("booking-title").textContent).toBe("Waiting for the clinic");
    expect(within(card).getByTestId("booking-by").textContent).toMatch(/If there is no answer by/);
    await u.click(within(card).getByTestId("cancel-request"));
    await u.click(within(card).getByRole("button", { name: "Yes, cancel" }));
    await waitFor(() => expect(mockVisit.bookings()[0]!.status).toBe("cancelled_by_patient"));
  });
});
