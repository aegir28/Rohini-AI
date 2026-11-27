// @vitest-environment jsdom
/**
 * Visit Flow, end to end on the screens: result screen -> Book -> doctor -> slot -> consent -> request -> the clinic sees
 * the request with the brief -> approve -> the patient's notice -> Add to calendar -> Change time. The patient's side and
 * the clinic's side run on the in-browser samples; the clinic side below is LINKED to the patient's sample (it lists the
 * same booking and shows the very brief the patient previewed), so a request made in one is seen in the other.
 *
 * Asserted: at most 4 taps for the patient to send a request and at most 2 for the doctor to answer one (a notification
 * tap and Approve), and that no payment, WhatsApp, source link or diagnosis appears anywhere along the way.
 */
import { cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { ClinicBooking, VisitClinicApi } from "@/domain/visit-clinic";

const h = vi.hoisted(() => ({
  clinicApi: null as unknown,
  search: "",
  nearby: vi.fn(),
  listPeople: vi.fn(),
  listCases: vi.fn(),
  push: vi.fn(),
}));

vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return {
    ...actual,
    api: {
      getNearbyPartners: h.nearby,
      listPeople: h.listPeople,
      listCases: h.listCases,
      getMyClinics: () => Promise.resolve([{ id: "p1", code: "NARAYANABGLR", label: "Narayana Health City", kind: "clinic", subscriptionStatus: "active", accepting: true }]),
    },
  };
});
vi.mock("@/lib/api/visit-clinic", () => ({ visitClinicApi: new Proxy({}, { get: (_t, p: string) => (h.clinicApi as Record<string, unknown>)[p] }) }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: h.push, replace: vi.fn() }), useSearchParams: () => new URLSearchParams(h.search) }));
vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ user: { email: "doc@example.com" } }) }));
vi.mock("@/components/appointments/apply-clinic", () => ({ ApplyClinic: () => <div data-testid="apply" /> }));
vi.mock("@/components/clinic/clinic-billing", () => ({ ClinicBillingCard: () => <div data-testid="billing-card" /> }));
vi.mock("@/features/push/push", () => ({ pushSupported: () => false, enablePush: vi.fn(), disablePush: vi.fn() }));
vi.mock("@/features/settings/notify", () => ({ readNotify: () => "off", saveNotify: vi.fn() }));

import { ClinicV2 } from "@/components/clinic-v2/clinic-v2";
import { BookDoctorButton } from "@/components/report/book-doctor-button";
import { BookFlow } from "@/components/visit/book-flow";
import { MyBookings } from "@/components/visit/my-bookings";
import { Inbox } from "@/components/visit/notices";
import { visitApi } from "@/lib/api/visit-patient";
import { invalidateQueries } from "@/lib/use-query";
import { createVisitClinicMock } from "@/mocks/visit-clinic-mock";
import { mockVisit } from "@/mocks/visit-patient-mock";

const NEARBY = [{ id: "n1", code: "NARAYANABGLR", label: "Narayana Health City", kind: "clinic" as const, city: "Indore", specialty: "General", address: "12 Example Road, Indore", featured: false, distanceKm: 1.2 }];
const ME = { id: "me", displayName: "Asha K", relation: "self", isSelf: true, createdAt: "2026-01-01T00:00:00Z", sex: "F", ageYears: 41 };

/** Things that must never appear: money, WhatsApp, a source link, a diagnosis or a "possible condition". The words
 *  "does not diagnose" in the disclaimer are fine; a claim is not. */
const BANNED = /payment|\bpay\b|₹|rupee|razorpay|\bupi\b|whatsapp|wa\.me|source link|diagnosis:|diagnosed with|possible condition|you (may|might) have|\bprescribe\b/i;
function assertClean(where: string) {
  const text = document.body.textContent ?? "";
  expect(text, where).not.toMatch(BANNED);
  for (const a of Array.from(document.querySelectorAll("a[href]"))) {
    const href = a.getAttribute("href") ?? "";
    // only the app's own paths, a phone call, and the map search for directions
    expect(href, `${where}: ${href}`).toMatch(/^(\/|tel:|https:\/\/www\.google\.com\/maps\/search\/)/);
    expect(href, where).not.toMatch(BANNED);
  }
}

/** The clinic's screens, reading the SAME booking the patient made and the very brief the patient previewed. */
function linkedClinicApi(): VisitClinicApi {
  const base = createVisitClinicMock(() => Date.now(), "owner");
  const asClinic = (): ClinicBooking[] =>
    mockVisit.bookings().map((b) => ({
      id: b.id,
      status: b.status,
      slotStart: b.slotStart,
      slotEnd: b.slotEnd,
      isNewPatient: true,
      expiresAt: b.expiresAt,
      createdAt: new Date().toISOString(),
      patientName: "Asha K",
      patientAge: 41,
      patientSex: "female",
      bookedFor: "self",
      shareBrief: b.shareBrief,
      shareContact: b.shareContact,
      linkId: b.shareActive ? b.linkId : undefined,
      patientBlocked: false,
    }));
  return {
    ...base,
    listBookings: async () => asClinic(),
    getBrief: async (_p, bookingId) => (asClinic().find((b) => b.id === bookingId)?.linkId ? visitApi.getDoctorBrief("case-1") : null),
    confirm: async (_p, id) => {
      mockVisit.confirm(id);
      invalidateQueries();
    },
  };
}

let patientTaps = 0;
let doctorTaps = 0;
const patient = userEvent.setup;
async function tap(who: "patient" | "doctor", u: ReturnType<typeof userEvent.setup>, el: Element) {
  if (who === "patient") patientTaps += 1;
  else doctorTaps += 1;
  await u.click(el);
}

beforeEach(() => {
  patientTaps = 0;
  doctorTaps = 0;
  mockVisit.reset();
  invalidateQueries();
  h.search = "";
  window.localStorage.clear();
  window.sessionStorage.clear();
  window.localStorage.setItem("rohini.visit.city.v1", "indore");
  vi.stubEnv("NEXT_PUBLIC_VISIT_FLOW_ENABLED", "true");
  h.nearby.mockReset().mockResolvedValue(NEARBY);
  h.listPeople.mockReset().mockResolvedValue({ people: [ME], maxOthers: 5, slotsLeft: 5 });
  h.listCases.mockReset().mockResolvedValue([]);
  h.clinicApi = linkedClinicApi();
});
afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
});

/** The patient's side: result screen to "Request sent" in 4 taps. Returns the new booking's id. */
async function patientSendsRequest(): Promise<string> {
  const u = patient();
  render(<BookDoctorButton caseId="case-1" runId="run-1" lang="en" />);
  assertClean("result screen");
  const book = screen.getByTestId("book-doctor");
  const href = book.getAttribute("href")!;
  book.addEventListener("click", (e) => e.preventDefault()); // the test follows the link by hand
  await tap("patient", u, book); // tap 1: Book (a link; the test follows it by hand)
  cleanup();

  const q = new URL(href, "http://x").searchParams;
  render(<BookFlow caseId={q.get("case")!} runId={q.get("run")!} />);
  await screen.findAllByTestId("doctor-row");
  await waitFor(() => expect((screen.getByTestId("doctor-row") as HTMLButtonElement).disabled).toBe(false));
  assertClean("doctor list");
  expect(screen.getByTestId("doctor-address").textContent).toBe("12 Example Road, Indore");
  await tap("patient", u, screen.getByTestId("doctor-row")); // tap 2: the doctor (a free time is already chosen)
  await screen.findByTestId("time-step");
  expect(screen.getByTestId("slot-picker")).toBeTruthy(); // the slot step is on screen, pre-selected
  assertClean("time and consent");
  await tap("patient", u, screen.getByTestId("agree-tick")); // tap 3: agree
  await tap("patient", u, screen.getByTestId("send-request")); // tap 4: send
  expect(await screen.findByTestId("request-sent")).toBeTruthy();
  assertClean("request sent");
  cleanup();
  const booking = mockVisit.bookings()[0]!;
  expect(booking.status).toBe("requested");
  expect(booking.shareBrief).toBe(true);
  return booking.id;
}

describe("the whole visit flow", () => {
  it("the patient needs at most 4 taps and the doctor at most 2; the clinic sees the same brief; the patient is told and can add it to the calendar", async () => {
    const id = await patientSendsRequest();
    expect(patientTaps).toBeLessThanOrEqual(4);

    // The doctor: a notification tap opens the request page (tap 1), Approve is tap 2.
    const d = userEvent.setup();
    h.search = `partner=p1&request=${id}`; // what the tapped notice's deep link carries
    doctorTaps += 1;
    render(<ClinicV2 />);
    const view = await screen.findByTestId("request-view");
    expect(view.textContent).toContain("Asha");
    const seenByPatient = await visitApi.getDoctorBrief("case-1");
    const blocks = await within(view).findByTestId("brief-blocks");
    expect(blocks.textContent).toContain(seenByPatient!.reason[0]); // exactly what the patient previewed
    expect(blocks.textContent).toContain(seenByPatient!.medicines[0]);
    assertClean("clinic request page");
    await tap("doctor", d, within(view).getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(mockVisit.bookings()[0]!.status).toBe("confirmed"));
    expect(doctorTaps).toBeLessThanOrEqual(2);
    cleanup();

    // The patient is told, in the inbox.
    render(<Inbox />);
    const row = await screen.findByTestId("notice-row");
    expect(row.textContent).toContain("Appointment confirmed");
    expect(row.textContent).toContain("Narayana Health City");
    assertClean("patient inbox");
    cleanup();

    // The confirmed booking: address, directions on that address, and the calendar file.
    const created: Blob[] = [];
    (URL as unknown as { createObjectURL: (b: Blob) => string }).createObjectURL = (b) => (created.push(b), "blob:x");
    (URL as unknown as { revokeObjectURL: () => void }).revokeObjectURL = () => undefined;
    const u = patient();
    render(<MyBookings focusId={id} />);
    const card = await screen.findByTestId("booking-card");
    expect(card.getAttribute("data-status")).toBe("confirmed");
    expect(screen.getByTestId("booking-address").textContent).toBe("12 Example Road, Indore");
    expect(decodeURIComponent(screen.getByTestId("directions").getAttribute("href")!)).toContain("12 Example Road, Indore");
    assertClean("confirmed booking");
    await u.click(screen.getByTestId("add-to-calendar"));
    expect(created).toHaveLength(1);
    const ics = await created[0]!.text();
    expect(ics).toContain("BEGIN:VEVENT");
    expect(ics).toContain("12 Example Road\\, Indore");
    expect(ics).not.toMatch(/Asha|diagnos|medicine|cough/i);

    // Change time: one link to the same clinic; then the new time is a request the clinic decides again.
    const change = screen.getByTestId("change-time");
    expect(change.getAttribute("href")).toContain(`reschedule=${id}`);
    cleanup();
    const before = mockVisit.bookings()[0]!.slotStart;
    render(<BookFlow rescheduleId={id} />);
    expect(await screen.findByTestId("reschedule-step")).toBeTruthy();
    expect(screen.queryByTestId("doctor-row")).toBeNull(); // no doctor list: the clinic is the same
    assertClean("change time");
    await u.click(screen.getByTestId("reschedule-send"));
    expect(await screen.findByTestId("time-requested")).toBeTruthy();
    expect(mockVisit.bookings()[0]!.status).toBe("requested");
    expect(mockVisit.bookings()[0]!.slotStart).not.toBe(before);
  });

  it("the doctor can also answer straight from the home queue in one tap", async () => {
    await patientSendsRequest();
    const d = userEvent.setup();
    render(<ClinicV2 />);
    const card = await screen.findByTestId("request-card");
    expect(await within(card).findByTestId("brief-preview")).toBeTruthy(); // the brief's first lines, no extra tap
    assertClean("clinic home");
    await tap("doctor", d, within(card).getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(mockVisit.bookings()[0]!.status).toBe("confirmed"));
    expect(doctorTaps).toBe(1);
  });
});
