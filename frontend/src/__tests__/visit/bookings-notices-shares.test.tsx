// @vitest-environment jsdom
import { act, cleanup, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const nav = vi.hoisted(() => ({ push: vi.fn() }));
vi.mock("next/navigation", () => ({ useRouter: () => ({ push: nav.push, replace: vi.fn() }), useSearchParams: () => new URLSearchParams() }));

import { BookingCard, directionsHref } from "@/components/visit/booking-card";
import { MyBookings, orderBookings } from "@/components/visit/my-bookings";
import { Inbox, NoticeBell, safeNoticeHref } from "@/components/visit/notices";
import { SharedWithDoctors } from "@/components/visit/shared-with-doctors";
import type { VisitBooking } from "@/domain/visit-patient";
import { buildIcs, groupByDay, istDay, istTime, whenLabel } from "@/features/visit/time";
import { visitApi } from "@/lib/api/visit-patient";
import { mockSlotsFor, mockVisit } from "@/mocks/visit-patient-mock";

async function book(code = "NARAYANABGLR", brief = true, slotIndex = 0) {
  const slot = mockSlotsFor(code)[slotIndex]!;
  const id = await visitApi.createBooking({
    code,
    slotStart: slot.start,
    consentVersion: "vf2.1",
    share: { brief, contact: false, days: 30 },
    patient: { name: "Asha K", age: 41, sex: "female", bookedFor: "self" },
    ...(brief ? { caseId: "case-1", runId: "run-1" } : {}),
  });
  return id;
}

const B: VisitBooking = { id: "b1", clinicLabel: "City Clinic", slotStart: "2026-12-01T04:30:00+00:00", slotEnd: "2026-12-01T05:00:00+00:00", status: "requested", expiresAt: "2026-12-01T03:00:00+00:00", shareBrief: true, shareContact: false, shareActive: true, createdAt: "2026-11-30" };

beforeEach(() => {
  mockVisit.reset();
  nav.push.mockReset();
  window.localStorage.clear();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.restoreAllMocks();
});

describe("India time", () => {
  it("shows instants in Asia/Kolkata (UTC+05:30) and groups slots by India day", () => {
    expect(istTime("2026-12-01T04:30:00+00:00")).toBe("10:00 AM");
    expect(istTime("2026-12-01T18:30:00+00:00")).toBe("12:00 AM");
    expect(istDay("2026-12-01T19:00:00+00:00")).toBe("2026-12-02"); // 00:30 next day in India
    const g = groupByDay([
      { start: "2026-12-01T19:00:00+00:00", end: "x" },
      { start: "2026-12-01T04:30:00+00:00", end: "x" },
      { start: "2026-12-01T05:00:00+00:00", end: "x" },
    ]);
    expect(g.map((d) => [d.day, d.slots.length])).toEqual([["2026-12-01", 2], ["2026-12-02", 1]]);
    expect(whenLabel("2026-12-05T04:30:00+00:00", "en", Date.UTC(2026, 11, 1))).toMatch(/^Sat, 5 Dec, 10:00 AM$/);
    expect(whenLabel("2026-12-02T04:30:00+00:00", "en", Date.UTC(2026, 11, 1, 5))).toBe("Tomorrow, 10:00 AM");
  });
});

describe("the calendar file", () => {
  it("is a valid one-event .ics in UTC, with CRLF lines and no health or patient detail", () => {
    const ics = buildIcs({ id: "b1", clinicLabel: "City, Clinic; Indore", slotStart: "2026-12-01T04:30:00+00:00", slotEnd: "2026-12-01T05:00:00+00:00" }, "en", new Date("2026-11-30T10:00:00Z"));
    const lines = ics.split("\r\n");
    expect(lines[0]).toBe("BEGIN:VCALENDAR");
    expect(lines).toContain("DTSTART:20261201T043000Z");
    expect(lines).toContain("DTEND:20261201T050000Z");
    expect(lines).toContain("DTSTAMP:20261130T100000Z");
    expect(lines).toContain("UID:b1@rohini.ai");
    expect(lines).toContain("SUMMARY:Appointment at City\\, Clinic\\; Indore");
    expect(lines.filter((l) => l === "BEGIN:VEVENT")).toHaveLength(1);
    expect(ics.endsWith("END:VCALENDAR\r\n")).toBe(true);
    expect(ics).not.toMatch(/Asha|diagnos|medicine/i);
  });
});

describe("a booking in each state", () => {
  const card = (b: Partial<VisitBooking>) => render(<ul><BookingCard booking={{ ...B, ...b }} lang="en" /></ul>);

  it("waiting: says so, when it ends by itself, what happens next, and cancels only after a confirm", async () => {
    const id = await book();
    const b = mockVisit.bookings()[0]!;
    const u = userEvent.setup();
    card(b);
    expect(screen.getByTestId("booking-title").textContent).toBe("Waiting for the clinic");
    expect(screen.getByTestId("booking-by").textContent).toContain("Narayana Health City will answer here in the app");
    expect(screen.getByText(/What happens next/)).toBeTruthy();
    await u.click(screen.getByTestId("cancel-request"));
    await u.click(screen.getByRole("button", { name: "No, keep it" }));
    expect(mockVisit.bookings()[0]!.status).toBe("requested");
    await u.click(screen.getByTestId("cancel-request"));
    await u.click(screen.getByRole("button", { name: "Yes, cancel" }));
    await waitFor(() => expect(mockVisit.bookings().find((x) => x.id === id)!.status).toBe("cancelled_by_patient"));
  });

  it("proposed another time: shows the old and new time, accept and decline are one tap each", async () => {
    await book();
    mockVisit.propose();
    const u = userEvent.setup();
    const view = card(mockVisit.bookings()[0]!);
    expect(screen.getByTestId("booking-title").textContent).toBe("Narayana Health City suggests another time");
    expect(screen.getByText(/You asked for/)).toBeTruthy();
    await u.click(screen.getByTestId("accept-proposal"));
    expect(mockVisit.bookings()[0]!.status).toBe("confirmed");
    view.unmount();

    await book("APOLLOBGLR", false);
    mockVisit.propose(mockVisit.bookings()[0]!.id);
    card(mockVisit.bookings()[0]!);
    await u.click(screen.getByTestId("decline-proposal"));
    expect(mockVisit.bookings()[0]!.status).toBe("cancelled_by_patient");
  });

  it("confirmed: date, time, clinic, calendar file made in the browser, directions, call, change and cancel", async () => {
    const created: Blob[] = [];
    (URL as unknown as { createObjectURL: (b: Blob) => string }).createObjectURL = (b) => (created.push(b), "blob:x");
    (URL as unknown as { revokeObjectURL: () => void }).revokeObjectURL = () => undefined;
    const u = userEvent.setup();
    card({ status: "confirmed", clinicPhone: "+91 98000 11122", reply: "Come at 10" });
    expect(screen.getByTestId("booking-title").textContent).toBe("Confirmed");
    expect(screen.getByText("City Clinic")).toBeTruthy();
    expect(screen.getByTestId("booking-when").textContent).toMatch(/10:00 AM$/);
    await u.click(screen.getByTestId("add-to-calendar"));
    expect(created).toHaveLength(1);
    expect(created[0]!.type).toContain("text/calendar");
    expect(await created[0]!.text()).toContain("DTSTART:20261201T043000Z");
    expect(screen.getByTestId("directions").getAttribute("href")).toBe(directionsHref("City Clinic"));
    expect(screen.getByTestId("directions").getAttribute("href")).toContain("google.com/maps/search");
    expect(screen.getByRole("link", { name: /Call the clinic/ }).getAttribute("href")).toBe("tel:+919800011122");
    expect(screen.getByTestId("booking-reply").textContent).toBe("The clinic wrote: Come at 10");
    expect(screen.getByTestId("change-time")).toBeTruthy();
    expect(screen.getByTestId("cancel-appointment")).toBeTruthy();
  });

  it("changing the time is one step at the same clinic: a link to the slot picker, nothing is cancelled first", async () => {
    await book();
    mockVisit.confirm();
    card(mockVisit.bookings()[0]!);
    const change = screen.getByTestId("change-time");
    expect(change.getAttribute("href")).toMatch(new RegExp(`^/book/?\\?reschedule=${mockVisit.bookings()[0]!.id}$`));
    expect(screen.queryByTestId("confirm-ask")).toBeNull();
    expect(mockVisit.bookings()[0]!.status).toBe("confirmed");
  });

  it.each([
    ["declined", /could not take this request/, /That is okay/],
    ["expired", /No answer in time/, /did not answer in time/],
    ["cancelled_by_clinic", /clinic cancelled/, /choose another doctor/],
    ["cancelled_by_patient", /You cancelled this/, /choose another doctor/],
  ] as const)("%s: a friendly line and Choose another doctor", (status, title, body) => {
    card({ status, shareActive: false });
    expect(screen.getByTestId("booking-title").textContent).toMatch(title);
    expect(screen.getByTestId("booking-card").textContent).toMatch(body);
    const choose = screen.getByTestId("choose-another");
    expect(choose.textContent).toBe("Choose another doctor");
    expect(choose.getAttribute("href")).toMatch(/^\/book\/?$/);
    expect(screen.queryByTestId("cancel-request")).toBeNull();
  });

  it("speaks Hindi and Hinglish", () => {
    const { unmount } = render(<ul><BookingCard booking={B} lang="hi" /></ul>);
    expect(screen.getByTestId("booking-title").textContent).toBe("क्लीनिक के जवाब का इंतज़ार");
    unmount();
    render(<ul><BookingCard booking={B} lang="hinglish" /></ul>);
    expect(screen.getByTestId("booking-title").textContent).toBe("Clinic ke jawab ka intezaar");
  });
});

describe("the bookings page", () => {
  it("puts the booking a notice opened first, then live ones, then finished ones", () => {
    const mk = (id: string, status: VisitBooking["status"], slotStart: string) => ({ ...B, id, status, slotStart });
    const out = orderBookings([mk("old", "declined", "2026-11-01T04:00:00+00:00"), mk("late", "requested", "2026-12-09T04:00:00+00:00"), mk("soon", "confirmed", "2026-12-02T04:00:00+00:00"), mk("opened", "expired", "2026-10-01T04:00:00+00:00")], "opened");
    expect(out.map((b) => b.id)).toEqual(["opened", "soon", "late", "old"]);
  });

  it("refreshes about every 60 seconds and when the app comes back to the front, without push", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    await book();
    render(<MyBookings />);
    await screen.findByText("Waiting for the clinic");
    mockVisit.confirm();
    expect(screen.queryByText("Confirmed")).toBeNull(); // nothing yet: it has not asked again
    await act(async () => {
      await vi.advanceTimersByTimeAsync(61_000);
    });
    expect(await screen.findByText("Confirmed")).toBeTruthy();
    // and on focus
    mockVisit.decline();
    expect(screen.queryByText(/could not take/)).toBeNull();
    await act(async () => {
      window.dispatchEvent(new Event("focus"));
    });
    expect(await screen.findByText(/could not take this request/)).toBeTruthy();
  });

  it("is friendly when there is nothing yet", async () => {
    render(<MyBookings />);
    expect(await screen.findByText("No bookings yet.")).toBeTruthy();
    expect(screen.getByTestId("book-new").textContent).toBe("Choose another doctor");
  });
});

describe("notices", () => {
  it("the bell shows the unread count, names it for TalkBack, and refreshes every 60 seconds", async () => {
    vi.useFakeTimers({ shouldAdvanceTime: true });
    render(<NoticeBell />);
    const bell = await screen.findByTestId("notice-bell");
    expect(bell.getAttribute("aria-label")).toBe("Notices");
    expect(screen.queryByTestId("notice-badge")).toBeNull();
    await book();
    mockVisit.confirm();
    mockVisit.propose();
    await act(async () => {
      await vi.advanceTimersByTimeAsync(61_000);
    });
    await waitFor(() => expect(screen.getByTestId("notice-bell").getAttribute("aria-label")).toBe("Notices, 2 unread"));
    expect(screen.getByTestId("notice-badge").textContent).toBe("2");
    expect(bell.getAttribute("href")).toMatch(/^\/notices\/?$/);
  });

  it("the inbox lists notices, opens the target on tap and marks it read; mark all read clears the rest", async () => {
    await book();
    mockVisit.confirm();
    mockVisit.propose();
    const u = userEvent.setup();
    render(<Inbox />);
    const rows = await screen.findAllByTestId("notice-row");
    expect(rows).toHaveLength(2);
    expect(rows.every((r) => r.getAttribute("data-read") === "false")).toBe(true);
    expect(rows[0]!.textContent).toContain("Another time suggested");
    await u.click(rows[0]!);
    const target = mockVisit.bookings()[0]!.id;
    await waitFor(() => expect(nav.push).toHaveBeenCalledWith(`/appointments?booking=${target}`));
    expect(await visitApi.unreadCount()).toBe(1);
    await u.click(await screen.findByTestId("mark-all-read"));
    await waitFor(async () => expect(await visitApi.unreadCount()).toBe(0));
  });

  it("only ever opens a bookings place, whatever the server sends", () => {
    expect(safeNoticeHref("/appointments?booking=abc-123")).toBe("/appointments?booking=abc-123");
    expect(safeNoticeHref("/appointments")).toBe("/appointments");
    expect(safeNoticeHref("https://evil.example/x")).toBe("/appointments/");
    expect(safeNoticeHref("//evil.example")).toBe("/appointments/");
    expect(safeNoticeHref("/clinic?partner=p&request=r")).toBe("/appointments/");
    expect(safeNoticeHref("/appointments?booking=<script>")).toBe("/appointments/");
  });

  it("is localised in Hindi: title and body from the type and params, not the server English", async () => {
    window.localStorage.setItem("sevoai.reportLanguage.v1", "hi");
    await book();
    mockVisit.confirm();
    render(<Inbox />);
    const row = await screen.findByTestId("notice-row");
    await waitFor(() => expect(row.textContent).toContain("अपॉइंटमेंट पक्का हुआ"));
    // The body is written in Hindi from the type and params (clinic name and time); the server's English sentence is not shown.
    expect(row.textContent).toContain("के लिए आपका अनुरोध पक्का किया");
    expect(row.textContent).not.toMatch(/confirmed your request/);
  });
});

describe("Shared with doctors", () => {
  it("lists the clinic, what was shared and until when, and says when nothing is shared", async () => {
    const empty = render(<SharedWithDoctors />);
    expect(await screen.findByText("You have not shared anything with a doctor.")).toBeTruthy();
    empty.unmount();
    await book();
    render(<SharedWithDoctors />);
    const row = await screen.findByTestId("share-row");
    expect(row.textContent).toContain("Narayana Health City");
    expect(row.textContent).toContain("Shared: one-page brief, name, age and sex");
    expect(row.textContent).toMatch(/Until \d{1,2} \w{3} 20\d\d/);
    expect(row.textContent).toContain("Not opened yet");
  });

  it("Stop sharing asks first; No changes nothing; Yes revokes and says the appointment was cancelled", async () => {
    const spy = vi.spyOn(visitApi, "revokeShare");
    await book();
    const u = userEvent.setup();
    render(<SharedWithDoctors />);
    const row = await screen.findByTestId("share-row");
    await u.click(within(row).getByTestId("stop-sharing"));
    expect(within(row).getByTestId("stop-confirm").textContent).toContain("Stop sharing with Narayana Health City?");
    await u.click(within(row).getByRole("button", { name: "No, keep sharing" }));
    expect(spy).not.toHaveBeenCalled();
    await u.click(within(row).getByTestId("stop-sharing"));
    await u.click(within(row).getByTestId("stop-yes"));
    await waitFor(() => expect(spy).toHaveBeenCalledTimes(1));
    expect((await screen.findByTestId("share-note")).textContent).toBe("Sharing stopped and the appointment was cancelled.");
    await waitFor(() => expect(screen.getByTestId("share-row").getAttribute("data-active")).toBe("false"));
    expect(screen.getByTestId("share-row").textContent).toContain("Sharing stopped");
    expect(screen.queryByTestId("stop-sharing")).toBeNull();
    expect(mockVisit.bookings()[0]!.status).toBe("cancelled_by_patient");
  });
});
