import { describe, expect, it } from "vitest";
import type { CaseReport } from "@/domain/case-report";
import type { ClinicBooking } from "@/domain/visit-clinic";
import { briefFromCaseReport } from "@/lib/api/visit-clinic-wire";
import { parseDeepLink } from "@/components/clinic-v2/notices";
import { answerRate } from "@/components/admin/booking-health";
import { visitFlowEnabled } from "@/lib/visit-clinic/flag";
import {
  PRESETS,
  can,
  canMarkAttendance,
  firstName,
  insights,
  istDay,
  patientsFrom,
  previewLines,
  queue,
  searchPatients,
  slotPreview,
  slotTimes,
  todaysAppointments,
  waitingTooLong,
  weekStrip,
  windowProblems,
} from "@/lib/visit-clinic/logic";

const H = 3_600_000;
// 2026-12-01 10:00 India time = 04:30 UTC.
const NOW = Date.parse("2026-12-01T10:00:00+05:30");
const at = (offsetH: number) => new Date(NOW + offsetH * H).toISOString();
const b = (over: Partial<ClinicBooking>): ClinicBooking => ({
  id: "x",
  status: "requested",
  slotStart: at(26),
  slotEnd: at(26.25),
  isNewPatient: true,
  expiresAt: at(20),
  createdAt: at(-1),
  shareBrief: false,
  shareContact: false,
  patientBlocked: false,
  ...over,
});

describe("India time", () => {
  it("puts an instant on its India-time day, not the UTC day", () => {
    expect(istDay("2026-12-01T20:00:00Z")).toBe("2026-12-02"); // 01:30 next day in India
    expect(istDay("2026-12-01T04:30:00+00:00")).toBe("2026-12-01");
  });
});

describe("the approvals queue", () => {
  it("lists waiting requests soonest slot first, and drops one whose time to answer has passed", () => {
    const list = [b({ id: "late", slotStart: at(30) }), b({ id: "soon", slotStart: at(5), expiresAt: at(3) }), b({ id: "overdue", expiresAt: at(-0.1) }), b({ id: "done", status: "confirmed" })];
    expect(queue(list, NOW).map((x) => x.id)).toEqual(["soon", "late"]);
  });
  it("counts requests that used half of the promised answer time (the server expires them at the full time)", () => {
    const list = [b({ id: "old", createdAt: at(-13) }), b({ id: "new", createdAt: at(-1) })];
    expect(waitingTooLong(list, 24, NOW)).toBe(1);
    expect(waitingTooLong(list, 48, NOW)).toBe(0);
  });
});

describe("today and the week", () => {
  const list = [
    b({ id: "2", status: "confirmed", slotStart: at(3) }),
    b({ id: "1", status: "confirmed", slotStart: at(-1) }),
    b({ id: "tomorrow", status: "confirmed", slotStart: at(26) }),
    b({ id: "done", status: "completed", slotStart: at(-0.5) }),
    b({ id: "req", status: "requested", slotStart: at(2) }),
  ];
  it("shows today's confirmed or marked appointments in time order", () => {
    expect(todaysAppointments(list, NOW).map((x) => x.id)).toEqual(["1", "done", "2"]);
  });
  it("lets Came / Did not come be marked only once the slot has begun", () => {
    expect(canMarkAttendance(list[1], NOW)).toBe(true);
    expect(canMarkAttendance(list[0], NOW)).toBe(false);
  });
  it("makes a 7-day strip of confirmed counts", () => {
    const week = weekStrip(list, NOW);
    expect(week).toHaveLength(7);
    expect(week[0]).toMatchObject({ day: "2026-12-01", confirmed: 2 });
    expect(week[1]).toMatchObject({ day: "2026-12-02", confirmed: 1 });
  });
});

describe("insights", () => {
  it("counts this month only, with no claim beyond counts", () => {
    const list = [
      b({ id: "a", createdAt: at(-5), answeredAt: at(-4), status: "confirmed" }), // within 6 h
      b({ id: "b", createdAt: at(-9), answeredAt: at(-1), status: "declined" }), // answered after 8 h: over a 6-hour promise
      b({ id: "c", status: "expired", expiresAt: at(-2) }),
      b({ id: "d", status: "cancelled_by_patient", answeredAt: at(-1) }),
      b({ id: "e", status: "no_show", answeredAt: at(-1) }),
      b({ id: "old", createdAt: "2026-10-01T10:00:00+05:30", status: "no_show" }), // other month
    ];
    expect(insights(list, 6, NOW)).toEqual({ requests: 5, answeredInTime: 3, unanswered: 1, cancelled: 1, noShows: 1 });
    expect(Object.keys(insights(list, 6, NOW)).join()).not.toMatch(/saved|rank|score/i);
  });
});

describe("patients", () => {
  const list = [
    b({ id: "1", status: "completed", patientName: "Asha K", patientSex: "female", patientAge: 41, slotStart: at(-100), shareBrief: true, linkId: undefined }),
    b({ id: "2", status: "requested", patientName: "Asha K", patientSex: "female", patientAge: 41, slotStart: at(30), shareBrief: true, linkId: "l2" }),
    b({ id: "3", status: "confirmed", patientName: "Ravi T", slotStart: at(10), shareBrief: true }),
    b({ id: "4", status: "declined", slotStart: at(5) }), // details gone after a decline
  ];
  it("groups by the name as shared, keeps history, and counts requests with no name instead of listing them", () => {
    const { rows, withoutName } = patientsFrom(list);
    expect(withoutName).toBe(1);
    expect(rows.map((r) => r.name)).toEqual(["Asha K", "Ravi T"]);
    expect(rows[0].history.map((h) => h.id)).toEqual(["2", "1"]);
    expect(rows[0].lastVisit).toBe(list[0].slotStart);
  });
  it("says access withdrawn when a brief was shared but the link is gone, and not shared when it never was", () => {
    const { rows } = patientsFrom(list);
    expect(rows.find((r) => r.name === "Ravi T")?.access).toBe("withdrawn");
    expect(rows.find((r) => r.name === "Asha K")?.access).toBe("brief");
    expect(patientsFrom([b({ patientName: "Z" })]).rows[0].access).toBe("not_shared");
  });
  it("searches by name", () => {
    const { rows } = patientsFrom(list);
    expect(searchPatients(rows, " ravi ").map((r) => r.name)).toEqual(["Ravi T"]);
    expect(searchPatients(rows, "")).toHaveLength(2);
  });
});

describe("roles", () => {
  it("lets staff answer but not manage settings or the team; doctors manage settings but not the team", () => {
    expect([can("staff", "answer"), can("staff", "settings"), can("staff", "team"), can("staff", "block")]).toEqual([true, false, false, false]);
    expect([can("doctor", "answer"), can("doctor", "settings"), can("doctor", "team"), can("doctor", "block")]).toEqual([true, true, false, true]);
    expect([can("owner", "team"), can(undefined, "answer")]).toEqual([true, false]);
  });
});

describe("availability presets and the live preview", () => {
  it("the Mon to Sat 10 to 1 and 5 to 8 preset gives 24 fifteen-minute slots a day", () => {
    const p = PRESETS[0];
    expect(p.slotMinutes).toBe(15);
    expect(p.windows).toHaveLength(12);
    expect(slotTimes(p.windows, 0, 15)).toHaveLength(24);
    expect(slotTimes(p.windows, 0, 15)[0]).toBe("10:00");
    expect(slotTimes(p.windows, 0, 15)[11]).toBe("12:45"); // last slot before 1 pm
    expect(slotTimes(p.windows, 6, 15)).toEqual([]); // Sunday closed
  });
  it("only offers slots that fit in the window", () => {
    expect(slotTimes([{ weekday: 0, start: "10:00", end: "10:50" }], 0, 20)).toEqual(["10:00", "10:20"]);
  });
  it("previews closed days as none and today only after the least notice", () => {
    const windows = PRESETS[0].windows;
    const settings = { slotMinutes: 15 as const, horizonDays: 14, minNoticeMinutes: 60 };
    const preview = slotPreview(windows, settings, ["2026-12-02"], NOW);
    expect(preview).toHaveLength(7);
    expect(preview[0].times[0]).toBe("11:00"); // now is 10:00 and a hour of notice is needed
    expect(preview[1]).toMatchObject({ day: "2026-12-02", closed: true, times: [] });
    expect(preview[2].times).toHaveLength(24);
    expect(slotPreview(windows, { ...settings, horizonDays: 3 }, [], NOW)).toHaveLength(3);
  });
  it("finds the problems the server would answer 422 for", () => {
    expect(windowProblems([{ weekday: 0, start: "10:00", end: "10:00" }])).toEqual(["order"]);
    expect(windowProblems([{ weekday: 0, start: "10:00", end: "13:00" }, { weekday: 0, start: "12:00", end: "14:00" }])).toEqual(["overlap"]);
    expect(windowProblems([{ weekday: 0, start: "10:00", end: "13:00" }, { weekday: 0, start: "17:00", end: "20:00" }])).toEqual([]);
  });
});

describe("small helpers", () => {
  it("shows only the first name", () => {
    expect(firstName("Asha K")).toBe("Asha");
    expect(firstName(undefined)).toBeUndefined();
  });
  it("makes at most three preview lines", () => {
    const lines = previewLines({ reason: ["Fever", "Cough"], medicines: ["A", "B", "C", "D"], results: [], done: ["x"], pending: ["y"], questions: ["Q1", "Q2"] }, { reason: "Reason", medicines: "Medicines", question: "Question" });
    expect(lines).toEqual(["Reason: Fever, Cough", "Medicines: A, B, C", "Question: Q1"]);
    expect(previewLines({ reason: [], medicines: [], results: [], done: [], pending: [], questions: [] }, { reason: "r", medicines: "m", question: "q" })).toEqual([]);
  });
  it("reads a notice's deep link and ignores anything else", () => {
    expect(parseDeepLink("/clinic?partner=p1&request=b9")).toEqual({ partnerId: "p1", requestId: "b9" });
    expect(parseDeepLink("/clinic/?partner=p1")).toEqual({ partnerId: "p1", requestId: undefined });
    expect(parseDeepLink("/appointments?booking=1")).toEqual({});
  });
  it("is off unless the shared flag is 1 or true", () => {
    expect([visitFlowEnabled(undefined), visitFlowEnabled(""), visitFlowEnabled("0"), visitFlowEnabled("true"), visitFlowEnabled("1")]).toEqual([false, false, false, true, true]);
  });
  it("gives a rounded share, and none when there are no requests", () => {
    expect([answerRate(10, 7), answerRate(0, 0), answerRate(3, 1)]).toEqual([70, null, 33]);
  });
});

describe("the brief built from the shared case", () => {
  const text = (en: string) => ({ en, simple: en, hi: en, hinglish: en });
  const report = {
    symptoms: [
      { label: text("Cough, dry"), text: text("Cough"), from: "you" },
      { label: text("Rash"), text: text("Rash"), from: "records" },
    ],
    prescription_cards: [{ name: "Metformin", dose: "500 mg", form: "tablet" }],
    test_cards: [{ tests: [{ name: "HbA1c", value: "7.9 %", range: "4-5.6 %", date: "12 Mar 2026", colour: "red" }, { name: "Sodium", value: "140", range: null, date: null, colour: "green" }] }],
    prescription: { date: "13 Mar 2026", follow_up: { date: "12 Apr 2026" } },
    record_requests: [{ text: text("Chest scan image") }],
    questions: { current: [{ text: "Low?", score: 1 }, { text: "Top?", score: 9 }] },
    conditions: [{ text: text("Possible something"), rank: 1 }],
  } as unknown as CaseReport;
  it("carries the patient's own symptoms, medicines as written, flagged results, what is done and pending, and top questions", () => {
    const brief = briefFromCaseReport(report);
    expect(brief.reason).toEqual(["Cough"]);
    expect(brief.medicines).toEqual(["Metformin 500 mg tablet"]);
    expect(brief.results).toEqual([{ name: "HbA1c", value: "7.9 %", range: "4-5.6 %", date: "12 Mar 2026" }]);
    expect(brief.done).toContain("HbA1c (12 Mar 2026)");
    expect(brief.pending).toEqual(["Follow-up date written: 12 Apr 2026", "Chest scan image"]);
    expect(brief.questions).toEqual(["Top?", "Low?"]);
  });
  it("never carries a possible condition", () => {
    expect(JSON.stringify(briefFromCaseReport(report))).not.toMatch(/possible something/i);
  });
});
