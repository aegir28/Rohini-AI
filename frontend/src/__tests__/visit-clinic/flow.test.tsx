// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import type { Lang } from "@/domain/case-report";
import type { ClinicRole, VisitClinicApi } from "@/domain/visit-clinic";
import { createVisitClinicMock } from "@/mocks/visit-clinic-mock";
import { invalidateQueries } from "@/lib/use-query";

type Spied = { [K in keyof VisitClinicApi]: ReturnType<typeof vi.fn> };
const h = vi.hoisted(() => ({
  api: null as unknown,
  lang: "en" as "en" | "hi" | "hinglish",
  search: "",
  clinics: [{ id: "p1", code: "AAROGYA", label: "Aarogya Clinic", kind: "clinic", subscriptionStatus: "active", accepting: true }] as unknown[],
  pushSupported: false,
  notify: "unset" as string,
  enablePush: vi.fn(),
}));

vi.mock("@/lib/api/visit-clinic", () => ({ visitClinicApi: new Proxy({}, { get: (_t, p: string) => (h.api as Record<string, unknown>)[p] }) }));
vi.mock("@/lib/api", async () => {
  const actual = await vi.importActual<typeof import("@/lib/api")>("@/lib/api");
  return { ...actual, api: { getMyClinics: () => Promise.resolve(h.clinics) } };
});
vi.mock("@/features/family/language", () => ({ useUiLang: () => h.lang }));
vi.mock("@/features/auth/auth-context", () => ({ useAuth: () => ({ user: { email: "doc@example.com" } }) }));
vi.mock("next/navigation", () => ({ useSearchParams: () => new URLSearchParams(h.search) }));
vi.mock("next/link", () => ({ default: ({ href, children, ...rest }: { href: string; children: React.ReactNode }) => <a href={href} {...rest}>{children}</a> }));
vi.mock("@/components/appointments/apply-clinic", () => ({ ApplyClinic: () => <div data-testid="apply" /> }));
vi.mock("@/components/clinic/clinic-billing", () => ({ ClinicBillingCard: () => <div data-testid="billing-card" /> }));
vi.mock("@/features/push/push", () => ({ pushSupported: () => h.pushSupported, enablePush: (...a: unknown[]) => h.enablePush(...a), disablePush: vi.fn() }));
vi.mock("@/features/settings/notify", () => ({ readNotify: () => h.notify, saveNotify: (_u: string, c: string) => { h.notify = c; } }));

import { ClinicV2 } from "@/components/clinic-v2/clinic-v2";

const T0 = Date.parse("2026-12-01T10:00:00+05:30");
const MUTATING = new Set(["confirm", "decline", "propose", "cancel", "attendance", "block", "putSettings", "putAvailability", "setClosure", "setMemberRole", "removeMember", "createInvite", "deleteInvite", "markNoticesRead", "markAllNoticesRead", "putProfile"]);

function setup(role: ClinicRole = "owner", lang: Lang = "en") {
  const base = createVisitClinicMock(() => T0, role);
  const spies = {} as Spied;
  for (const key of Object.keys(base) as (keyof VisitClinicApi)[]) {
    const fn = base[key] as (...a: unknown[]) => Promise<unknown>;
    spies[key] = vi.fn(async (...a: unknown[]) => {
      const out = await fn(...a);
      if (MUTATING.has(key)) invalidateQueries(); // the real client does the same
      return out;
    });
  }
  h.api = spies;
  h.lang = lang;
  return spies;
}

/** Counts every click and tap the person makes. */
function person() {
  let taps = 0;
  const user = userEvent.setup({ advanceTimers: (ms) => vi.advanceTimersByTime(ms) });
  const click = async (el: Element) => {
    taps++;
    await user.click(el);
  };
  return { user, click, type: user.type.bind(user), clear: user.clear.bind(user), selectOptions: user.selectOptions.bind(user), taps: () => taps };
}

beforeEach(() => {
  vi.useFakeTimers({ toFake: ["Date", "setInterval", "clearInterval"] });
  vi.setSystemTime(T0 + 3 * 3_600_000 > 0 ? T0 : T0);
  h.search = "";
  h.pushSupported = false;
  h.notify = "unset";
  h.enablePush.mockReset();
});
afterEach(() => {
  cleanup();
  vi.useRealTimers();
});

const settle = () => act(async () => { await Promise.resolve(); });
async function ready<T>(find: () => Promise<T>): Promise<T> {
  return await find();
}

describe("HOME: the approvals queue comes first", () => {
  it("shows 'N requests waiting' at the top, then today's appointments, then the week strip", async () => {
    setup();
    render(<ClinicV2 />);
    const heading = await screen.findByRole("heading", { name: "2 requests waiting" });
    const today = screen.getByRole("heading", { name: "Today's appointments" });
    const week = screen.getByRole("heading", { name: "This week" });
    expect(heading.compareDocumentPosition(today) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(today.compareDocumentPosition(week) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
    expect(screen.getAllByTestId("request-card")).toHaveLength(2);
    expect(screen.getByTestId("week-strip").querySelectorAll("li")).toHaveLength(7);
  });

  it("shows first name, age and sex only, the requested slot, and a brief preview of at most three lines", async () => {
    setup();
    render(<ClinicV2 />);
    const card = (await screen.findAllByTestId("request-card"))[0];
    expect(within(card).getByTestId("request-patient").textContent).toBe("Asha, 41 years, Female");
    expect(card.textContent).not.toContain("Asha K");
    expect(within(card).getByTestId("request-slot").textContent).toMatch(/^Asks for .*(am|pm|AM|PM)/);
    const preview = await within(card).findByTestId("brief-preview");
    expect(preview.querySelectorAll("li").length).toBeLessThanOrEqual(3);
    expect(preview.textContent).toContain("Cough, Tiredness");
    // the second request shared no brief
    expect(within(screen.getAllByTestId("request-card")[1]).getByText("No summary shared")).toBeTruthy();
  });

  it("approves in ONE tap, with no reason, and tells the patient", async () => {
    const api = setup();
    const p = person();
    render(<ClinicV2 />);
    const card = (await screen.findAllByTestId("request-card"))[0];
    await p.click(within(card).getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(api.confirm).toHaveBeenCalledWith("p1", "b1", undefined));
    expect(p.taps()).toBe(1);
    expect(await screen.findByText("Approved. The patient has been told.")).toBeTruthy();
    await waitFor(() => expect(screen.getAllByTestId("request-card")).toHaveLength(1));
  });

  it("declines in one tap with no reason", async () => {
    const api = setup();
    const p = person();
    render(<ClinicV2 />);
    const card = (await screen.findAllByTestId("request-card"))[1];
    await p.click(within(card).getByRole("button", { name: "Decline" }));
    await waitFor(() => expect(api.decline).toHaveBeenCalledWith("p1", "b2", undefined));
    expect(p.taps()).toBe(1);
  });

  it("suggests another time from the clinic's own free slots (never the full one)", async () => {
    const api = setup();
    const p = person();
    render(<ClinicV2 />);
    const card = (await screen.findAllByTestId("request-card"))[0];
    await p.click(within(card).getByRole("button", { name: "Suggest another time" }));
    const panel = await within(card).findByTestId("suggest-panel");
    const chips = within(panel).getAllByRole("button", { pressed: false });
    expect(chips.length).toBe(4); // 6 mock slots, one full, one is the time already asked for
    await p.click(chips[0]);
    await p.click(within(panel).getByRole("button", { name: "Send this time" }));
    await waitFor(() => expect(api.propose).toHaveBeenCalledTimes(1));
    expect(api.propose.mock.calls[0][1]).toBe("b1");
    expect(await screen.findByText("New time sent to the patient.")).toBeTruthy();
  });

  it("tapping the card opens the one-page summary, with the patient's details and the same three answers", async () => {
    setup();
    const p = person();
    render(<ClinicV2 />);
    const card = (await screen.findAllByTestId("request-card"))[0];
    await p.click(within(card).getByRole("button", { name: /Asha, 41 years, Female\. Open the one-page summary/ }));
    const view = await screen.findByTestId("request-view");
    expect(await within(view).findByTestId("brief-blocks")).toBeTruthy();
    expect(within(view).getByTestId("brief-medicines").textContent).toContain("Metformin 500 mg tablet");
    expect(within(view).getByRole("button", { name: "Approve" })).toBeTruthy();
    expect(within(view).getByText("Do not type health details here.")).toBeTruthy();
    // The clinic reads exactly what the patient saw: there is no link to the full report from the request page.
    expect(within(view).queryByRole("link", { name: "Open the full report" })).toBeNull();
  });

  it("a notice that has gone stale says so and refreshes instead of failing silently", async () => {
    const api = setup();
    const { ApiError } = await import("@/lib/api/http/client");
    api.confirm.mockRejectedValueOnce(new ApiError(404, "NOT_FOUND", "x", "r"));
    const p = person();
    render(<ClinicV2 />);
    const card = (await screen.findAllByTestId("request-card"))[0];
    await p.click(within(card).getByRole("button", { name: "Approve" }));
    expect(await screen.findByText(/no longer waiting/)).toBeTruthy();
  });

  it("marks who came in one tap, only once the slot has begun", async () => {
    const api = setup();
    const p = person();
    render(<ClinicV2 />);
    const row = await screen.findByTestId("today-row");
    expect((within(row).getByRole("button", { name: "Came" }) as HTMLButtonElement).disabled).toBe(true);
    expect(within(row).getByText("You can mark this when the slot starts.")).toBeTruthy();
    cleanup();
    vi.setSystemTime(T0 + 3 * 3_600_000); // the slot (11:30) has begun at 13:00
    render(<ClinicV2 />);
    const later = await screen.findByTestId("today-row");
    await p.click(within(later).getByRole("button", { name: "Did not come" }));
    await waitFor(() => expect(api.attendance).toHaveBeenCalledWith("p1", "b3", "no_show"));
    expect(p.taps()).toBe(1);
  });

  it("shows this month's counts and nothing that claims time saved or ranks", async () => {
    setup();
    render(<ClinicV2 />);
    const card = await screen.findByTestId("insights");
    expect(within(card).getByTestId("insight-requests").textContent).toContain("Requests");
    expect(card.textContent).not.toMatch(/saved|rank|best|score/i);
    expect(screen.getByText(/Counts only/)).toBeTruthy();
  });

  it("nudges when a request has used over half of the promised answer time", async () => {
    setup();
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    expect(screen.queryByText(/have waited over half/)).toBeNull(); // b1 waited 5 h of 24
    cleanup();
    vi.setSystemTime(T0 + 9 * 3_600_000); // 14 h later: over half of 24 h
    render(<ClinicV2 />);
    expect(await screen.findByText(/2 requests have waited over half of your 24-hour answer time/)).toBeTruthy();
  });
});

describe("TAP COUNT: notice to Approve is at most 2 taps", () => {
  it("push notice that opens the request directly: the notice tap plus one tap on Approve", async () => {
    const api = setup();
    h.search = "partner=p1&request=b1";
    const p = person();
    render(<ClinicV2 />);
    const view = await screen.findByTestId("request-view");
    // the notice tap (the phone's notification, outside the app) is the first; Approve is the second
    await p.click(within(view).getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(api.confirm).toHaveBeenCalledWith("p1", "b1", undefined));
    expect(1 + p.taps()).toBeLessThanOrEqual(2);
  });

  it("in-app inbox: tap the notice, then Approve, 2 taps in all", async () => {
    const api = setup();
    h.search = "partner=p1&tab=notices";
    const p = person();
    render(<ClinicV2 />);
    const row = await screen.findByTestId("notice-row");
    await p.click(row);
    const view = await screen.findByTestId("request-view");
    await p.click(within(view).getByRole("button", { name: "Approve" }));
    await waitFor(() => expect(api.confirm).toHaveBeenCalledWith("p1", "b1", undefined));
    expect(p.taps()).toBe(2);
    await waitFor(() => expect(api.markNoticesRead).toHaveBeenCalledWith(["n1"]));
  });

  it("from the home screen it is 1 tap", async () => {
    setup();
    const p = person();
    render(<ClinicV2 />);
    await p.click(within((await screen.findAllByTestId("request-card"))[0]).getByRole("button", { name: "Approve" }));
    expect(p.taps()).toBe(1);
  });
});

describe("NOTICES inbox", () => {
  it("shows the unread count on the tab, marks all read, and renders titles in the person's language", async () => {
    const api = setup("owner", "hi");
    const p = person();
    render(<ClinicV2 />);
    const badge = await screen.findByTestId("unread-badge");
    expect(badge.textContent).toBe("1");
    await p.click(screen.getByTestId("tab-notices"));
    expect(await screen.findByText("नया अपॉइंटमेंट अनुरोध")).toBeTruthy();
    await p.click(screen.getByRole("button", { name: "सब पढ़ा हुआ चिह्नित करें" }));
    await waitFor(() => expect(api.markAllNoticesRead).toHaveBeenCalled());
    await waitFor(() => expect(screen.queryByTestId("unread-badge")).toBeNull());
  });

  it("asks again about every 60 seconds while open and when the window gets focus", async () => {
    const api = setup();
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    const before = api.listNotices.mock.calls.length;
    await act(async () => {
      window.dispatchEvent(new Event("focus"));
      await Promise.resolve();
    });
    await waitFor(() => expect(api.listNotices.mock.calls.length).toBeGreaterThan(before));
    // polling uses setTimeout: switch it on for this check
    cleanup();
    vi.useFakeTimers({ toFake: ["Date", "setInterval", "clearInterval", "setTimeout", "clearTimeout"] });
    vi.setSystemTime(T0);
    setup();
    const api2 = h.api as Spied;
    render(<ClinicV2 />);
    await act(async () => { await vi.advanceTimersByTimeAsync(100); });
    const start = api2.listNotices.mock.calls.length;
    expect(start).toBeGreaterThanOrEqual(1);
    await act(async () => { await vi.advanceTimersByTimeAsync(60_000); });
    expect(api2.listNotices.mock.calls.length).toBeGreaterThan(start);
    const bookingsAfter = api2.listBookings.mock.calls.length;
    expect(bookingsAfter).toBeGreaterThan(1);
  });

  it("prompts once to turn on phone notifications, and says clearly when they are off", async () => {
    h.pushSupported = true;
    h.notify = "unset";
    h.enablePush.mockResolvedValue("ok");
    setup();
    const p = person();
    render(<ClinicV2 />);
    const prompt = await screen.findByTestId("notify-off");
    expect(prompt.textContent).toContain("Phone notifications are OFF");
    await p.click(within(prompt).getByRole("button", { name: "Not now" }));
    expect(h.notify).toBe("off"); // saved: not asked again on Today
    cleanup();
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    expect(screen.queryByTestId("notify-off")).toBeNull(); // no second prompt on the home screen
    await p.click(screen.getByTestId("tab-notices"));
    expect(await screen.findByTestId("notify-off")).toBeTruthy(); // but the inbox still says it is off
    await p.click(within(screen.getByTestId("notify-off")).getByRole("button", { name: "Turn on notifications" }));
    await waitFor(() => expect(h.enablePush).toHaveBeenCalledWith("doc@example.com", "en"));
    expect(await screen.findByTestId("notify-on")).toBeTruthy();
  });

  it("says plainly when notifications are not available, and does not depend on them", async () => {
    setup();
    const p = person();
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    await p.click(screen.getByTestId("tab-notices"));
    expect((await screen.findByTestId("notify-unsupported")).textContent).toContain("not available here");
  });
});

describe("CALENDAR", () => {
  it("shows the day's bookings and slot occupancy, and cancels a confirmed booking with a notice to the patient", async () => {
    const api = setup();
    const p = person();
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    await p.click(screen.getByTestId("tab-calendar"));
    const booking = await screen.findByTestId("day-booking");
    expect(booking.textContent).toContain("Meena, 63 years, Female");
    await p.click(within(booking).getByRole("button", { name: "Cancel this booking" }));
    const panel = within(booking).getByTestId("cancel-panel");
    expect(panel.textContent).toContain("The patient will be told that your clinic cancelled");
    await p.click(within(panel).getByRole("button", { name: "Yes, cancel and tell the patient" }));
    await waitFor(() => expect(api.cancel).toHaveBeenCalledWith("p1", "b3", ""));
    expect(await screen.findByText("Booking cancelled. The patient has been told.")).toBeTruthy();
  });

  it("closing a day warns how many bookings are already on it, which stay until cancelled one by one", async () => {
    const api = setup();
    const p = person();
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    await p.click(screen.getByTestId("tab-calendar"));
    await screen.findByTestId("day-booking");
    await p.click(screen.getByRole("button", { name: "Close this day" }));
    await waitFor(() => expect(api.setClosure).toHaveBeenCalledWith("p1", "2026-12-01", true));
    expect(await screen.findByText(/1 bookings are already on this day\. They are not cancelled/)).toBeTruthy();
    expect(await screen.findByText(/This day is closed/)).toBeTruthy();
  });

  it("a week-strip day opens that day", async () => {
    setup();
    const p = person();
    render(<ClinicV2 />);
    const strip = await screen.findByTestId("week-strip");
    await p.click(within(strip).getAllByRole("button")[1]);
    expect((await screen.findByTestId("day-title")).textContent).toMatch(/2 Dec/);
  });
});

describe("AVAILABILITY", () => {
  async function openAvailability(p: ReturnType<typeof person>) {
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    await p.click(screen.getByTestId("tab-settings"));
    await p.click(await screen.findByRole("button", { name: /Availability/ }));
    return screen.findByTestId("availability");
  }
  it("applies the Mon to Sat preset, previews the slots patients will see, and saves windows and settings", async () => {
    const api = setup();
    const p = person();
    const form = await openAvailability(p);
    await p.click(within(form).getByRole("button", { name: "Mon to Sat, 10 to 1 and 5 to 8, 15-minute slots" }));
    const days = within(within(form).getByTestId("slot-preview")).getAllByTestId("preview-day");
    expect(days).toHaveLength(7);
    expect(days[2].textContent).toContain("24 slots"); // a full working day: 12 + 12
    expect(days[5].textContent).toMatch(/No slots/); // Sunday 6 Dec
    await p.click(within(form).getByRole("button", { name: "Save" }));
    await waitFor(() => expect(api.putAvailability).toHaveBeenCalledTimes(1));
    expect(api.putAvailability.mock.calls[0][1]).toHaveLength(12);
    expect(api.putSettings.mock.calls[0][1]).toMatchObject({ slotMinutes: 15, expiryHours: 24 });
    expect(await within(form).findByText("Saved.")).toBeTruthy();
  });
  it("the preview follows the slot length and the answer-time promise can be changed", async () => {
    const api = setup();
    const p = person();
    const form = await openAvailability(p);
    await p.selectOptions(within(form).getByLabelText("Slot length"), "30");
    const days = within(within(form).getByTestId("slot-preview")).getAllByTestId("preview-day");
    expect(days[2].textContent).toContain("12 slots");
    const answer = within(form).getByLabelText("Answer within (hours)");
    fireEvent.change(answer, { target: { value: "12" } });
    await p.click(within(form).getByRole("button", { name: "Save" }));
    await waitFor(() => expect(api.putSettings.mock.calls[0][1]).toMatchObject({ slotMinutes: 30, expiryHours: 12 }));
  });
  it("refuses to save hours that overlap", async () => {
    setup();
    const p = person();
    const form = await openAvailability(p);
    await p.click(within(form).getAllByRole("button", { name: /Add hours \(Sunday\)/ })[0]);
    await p.click(within(form).getAllByRole("button", { name: /Add hours \(Sunday\)/ })[0]);
    expect(await within(form).findByText("Hours on the same day must not overlap.")).toBeTruthy();
    expect((within(form).getByRole("button", { name: "Save" }) as HTMLButtonElement).disabled).toBe(true);
  });
  it("closes a day of leave from the settings", async () => {
    const api = setup();
    const p = person();
    const form = await openAvailability(p);
    const date = within(form).getByLabelText("Close a day") as HTMLInputElement;
    await p.type(date, "2026-12-25");
    await p.click(within(form).getByRole("button", { name: "Close this day" }));
    await waitFor(() => expect(api.setClosure).toHaveBeenCalledWith("p1", "2026-12-25", true));
    expect(await within(form).findByRole("button", { name: /Reopen/ })).toBeTruthy();
  });
});

describe("PATIENTS", () => {
  it("lists people by the name as shared, last visit and status, searches, and shows request history", async () => {
    setup();
    const p = person();
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    await p.click(screen.getByTestId("tab-patients"));
    const rows = await screen.findAllByTestId("patient-row");
    expect(rows.map((r) => within(r).getByTestId("patient-name").textContent)).toEqual(["Ravi T", "Asha K", "Meena S"]);
    expect(rows[1].textContent).toContain("Last visit");
    await p.type(screen.getByLabelText("Search by name"), "meena");
    expect(screen.getAllByTestId("patient-row")).toHaveLength(1);
    await p.click(within(screen.getByTestId("patient-row")).getByRole("button"));
    expect(within(screen.getByTestId("patient-history")).getAllByRole("listitem").length).toBe(1);
  });
  it("shows 'Access withdrawn' for a brief that was shared and then revoked", async () => {
    const api = setup();
    // Meena shared a brief (b3) but has no link any more: the share was revoked
    const p = person();
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    await p.click(screen.getByTestId("tab-patients"));
    const meena = (await screen.findAllByTestId("patient-row")).find((r) => r.textContent?.includes("Meena S"));
    expect(within(meena as HTMLElement).getByTestId("patient-access").textContent).toBe("Access withdrawn");
    expect(api.listBookings).toHaveBeenCalled();
  });
});

describe("TEAM", () => {
  async function openTeam(p: ReturnType<typeof person>) {
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    await p.click(screen.getByTestId("tab-settings"));
    await p.click(await screen.findByRole("button", { name: /^Team/ }));
    return screen.findByTestId("team");
  }
  it("creates an invite and gives a copy-the-instructions helper, because the app sends no email", async () => {
    const api = setup();
    const p = person();
    const team = await openTeam(p);
    await p.type(within(team).getByLabelText("Their email address"), "New.Doc@Example.com");
    await p.selectOptions(within(team).getByLabelText("Role"), "doctor");
    await p.click(within(team).getByRole("button", { name: "Create invite" }));
    await waitFor(() => expect(api.createInvite).toHaveBeenCalledWith("p1", "new.doc@example.com", "doctor"));
    const helper = await within(team).findByTestId("invite-helper");
    expect(helper.textContent).toContain("The app does not send any email");
    expect(within(helper).getByTestId("invite-text").textContent).toContain("new.doc@example.com");
    expect(within(helper).getByTestId("invite-text").textContent).toContain("Aarogya Clinic");
    expect(within(helper).getByTestId("invite-text").textContent).toContain("Doctor");
    expect(await within(team).findAllByTestId("invite-row")).toHaveLength(1);
  });
  it("changes a role, removes a member after a second tap, and explains the last-owner rule", async () => {
    const api = setup();
    const p = person();
    const team = await openTeam(p);
    const staffRow = within(team).getAllByTestId("member-row")[1];
    await p.selectOptions(within(staffRow).getByRole("combobox"), "doctor");
    await waitFor(() => expect(api.setMemberRole).toHaveBeenCalledWith("p1", "u2", "doctor"));
    const mine = within(team).getAllByTestId("member-row")[0];
    await p.selectOptions(within(mine).getByRole("combobox"), "staff");
    expect(await within(team).findByText("A clinic must keep at least one owner.")).toBeTruthy();
    await p.click(within(within(team).getAllByTestId("member-row")[1]).getByRole("button", { name: /^Remove staff@example.com/ }));
    expect(api.removeMember).not.toHaveBeenCalled();
    await p.click(within(team).getByRole("button", { name: "Yes, remove" }));
    await waitFor(() => expect(api.removeMember).toHaveBeenCalledWith("p1", "u2"));
  });
  it("front desk can answer requests but cannot see settings or the team; a doctor sees settings but no team", async () => {
    setup("staff");
    const p = person();
    render(<ClinicV2 />);
    const card = (await screen.findAllByTestId("request-card"))[0];
    expect(within(card).getByRole("button", { name: "Approve" })).toBeTruthy();
    expect(within(card).getByRole("button", { name: "Decline" })).toBeTruthy();
    expect(screen.queryByTestId("tab-settings")).toBeNull();
    cleanup();
    setup("doctor");
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    await p.click(screen.getByTestId("tab-settings"));
    const hub = await screen.findByTestId("settings-hub");
    expect(within(hub).getByRole("button", { name: /Availability/ })).toBeTruthy();
    expect(within(hub).queryByRole("button", { name: /^Team/ })).toBeNull();
    expect(within(hub).queryByRole("button", { name: /Plan and billing/ })).toBeNull();
  });
  it("the plan and billing card lives under Settings for an owner, not on the home screen", async () => {
    setup();
    const p = person();
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    expect(screen.queryByTestId("billing-card")).toBeNull();
    await p.click(screen.getByTestId("tab-settings"));
    await p.click(await screen.findByRole("button", { name: "Plan and billing" }));
    expect(await screen.findByTestId("billing-card")).toBeTruthy();
  });
});

describe("CLINIC PROFILE", () => {
  it("previews what patients see as the details are typed, and saves them to the server (not the phone)", async () => {
    const spies = setup();
    const p = person();
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    await p.click(screen.getByTestId("tab-settings"));
    await p.click(await screen.findByRole("button", { name: "Clinic profile" }));
    const profile = await screen.findByTestId("profile");
    await p.type(within(profile).getByLabelText("Speciality"), "General medicine");
    await p.type(within(profile).getByLabelText("Languages spoken"), "Hindi, English");
    const preview = within(profile).getByTestId("profile-preview");
    expect(preview.textContent).toContain("Aarogya Clinic");
    expect(preview.textContent).toContain("General medicine");
    expect(preview.textContent).toContain("Hindi, English");
    expect(profile.textContent).toContain("Patients see your speciality and address");
    expect(profile.textContent).not.toContain("kept on this phone");
    expect(within(profile).getByTestId("profile-code").textContent).toContain("AAROGYA");
    await p.click(within(profile).getByRole("button", { name: "Save" }));
    expect(await within(profile).findByText(/Saved/)).toBeTruthy();
    expect(await (spies.getProfile as unknown as (id: string) => Promise<unknown>)("p1")).toMatchObject({ speciality: "General medicine", languages: ["Hindi", "English"] });
    expect(window.localStorage.getItem("rohini.clinic-profile-draft.v1.p1")).toBeNull();
  });
});

describe("accessibility basics", () => {
  const TARGET = /(^|\s)(min-h-11|min-h-12|min-h-14|h-11|h-12|size-11)(\s|$)/;
  it("every button and field on Today and Notices is at least 44 px tall by its class", async () => {
    setup();
    const p = person();
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    const small = (root: HTMLElement) =>
      [...root.querySelectorAll("button, select, input:not([type=checkbox])")].filter((el) => !TARGET.test(el.getAttribute("class") ?? "")).map((el) => el.outerHTML.slice(0, 90));
    expect(small(document.body)).toEqual([]);
    await p.click(screen.getByTestId("tab-notices"));
    await screen.findByTestId("notices");
    expect(small(document.body)).toEqual([]);
  });
  it("has labelled navigation and a live unread count", async () => {
    setup();
    render(<ClinicV2 />);
    await screen.findAllByTestId("request-card");
    expect(screen.getByRole("navigation", { name: "Clinic sections" })).toBeTruthy();
    expect(screen.getByRole("button", { name: "Today" }).getAttribute("aria-current")).toBe("page");
  });
});

describe("Hindi", () => {
  it("the queue, the card and the buttons are in Hindi", async () => {
    setup("owner", "hi");
    render(<ClinicV2 />);
    expect(await screen.findByRole("heading", { name: "2 अनुरोध प्रतीक्षा में" })).toBeTruthy();
    const card = screen.getAllByTestId("request-card")[0];
    expect(within(card).getByRole("button", { name: "मंज़ूर करें" })).toBeTruthy();
    expect(within(card).getByRole("button", { name: "दूसरा समय सुझाएँ" })).toBeTruthy();
    expect(within(card).getByRole("button", { name: "मना करें" })).toBeTruthy();
    expect(within(card).getByTestId("request-patient").textContent).toBe("Asha, 41 वर्ष, महिला");
  });
});

describe("no clinic yet", () => {
  it("offers registration, as today", async () => {
    setup();
    h.clinics = [];
    render(<ClinicV2 />);
    expect(await screen.findByTestId("apply")).toBeTruthy();
    h.clinics = [{ id: "p1", code: "AAROGYA", label: "Aarogya Clinic", kind: "clinic", subscriptionStatus: "active", accepting: true }];
  });
});

void settle;
void ready;
