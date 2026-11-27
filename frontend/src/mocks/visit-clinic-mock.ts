import type {
  AvailabilityWindow,
  BookingSettings,
  ClinicBooking,
  ClinicInvite,
  ClinicMember,
  ClinicNotice,
  ClinicProfileData,
  ClinicRole,
  VisitBlock,
  VisitClinicApi,
} from "@/domain/visit-clinic";

/**
 * The in-browser sample of the clinic side of Visit Flow v2: synthetic people only ("Asha Test"), state kept in memory,
 * the same rules the server enforces (roles, the status machine, a closed day does not cancel bookings). It makes the
 * screens usable without a backend and gives the tests a stand-in. Nothing here is a real patient.
 */
const MIN = 60_000;
const HOUR = 60 * MIN;
const iso = (ms: number) => new Date(ms).toISOString();

export function createVisitClinicMock(now: () => number = () => Date.now(), role: ClinicRole = "owner"): VisitClinicApi {
  const today = new Date(now());
  today.setUTCMinutes(0, 0, 0);
  const at = (hours: number) => iso(today.getTime() + hours * HOUR);
  const mk = (id: string, status: ClinicBooking["status"], startH: number, over: Partial<ClinicBooking> = {}): ClinicBooking => ({
    id,
    status,
    slotStart: at(startH),
    slotEnd: iso(today.getTime() + startH * HOUR + 15 * MIN),
    isNewPatient: true,
    expiresAt: at(startH - 1),
    createdAt: at(-3),
    shareBrief: false,
    shareContact: false,
    patientBlocked: false,
    ...over,
  });
  const bookings: ClinicBooking[] = [
    mk("b1", "requested", 26, { patientName: "Asha K", patientAge: 41, patientSex: "female", shareBrief: true, linkId: "l1", createdAt: at(-5) }),
    mk("b2", "requested", 28, { patientName: "Ravi T", patientAge: 8, patientSex: "male", bookedFor: "someone_else", isNewPatient: false }),
    mk("b3", "confirmed", 2, { patientName: "Meena S", patientAge: 63, patientSex: "female", answeredAt: at(-2), isNewPatient: false, shareBrief: true }),
    mk("b4", "completed", -30, { patientName: "Asha K", patientAge: 41, patientSex: "female", answeredAt: at(-40), isNewPatient: false }),
  ];
  let settings: BookingSettings = { slotMinutes: 15, capacity: 1, horizonDays: 14, minNoticeMinutes: 60, expiryHours: 24, timezone: "Asia/Kolkata" };
  let windows: AvailabilityWindow[] = [0, 1, 2, 3, 4, 5].flatMap((weekday) => [
    { weekday, start: "10:00", end: "13:00" },
    { weekday, start: "17:00", end: "20:00" },
  ]);
  let closures: string[] = [];
  let members: ClinicMember[] = [
    { userId: "u1", email: "owner@example.com", role, isMe: true },
    { userId: "u2", email: "staff@example.com", role: "staff", isMe: false },
  ];
  let invites: ClinicInvite[] = [];
  let profile: ClinicProfileData = { languages: [] };
  let notices: ClinicNotice[] = [
    { id: "n1", partnerId: "p1", type: "new_request", title: "New appointment request", body: "A new request is waiting.", deepLink: "/clinic?partner=p1&request=b1", createdAt: at(-1), read: false },
  ];
  let nextId = 100;
  const find = (id: string) => bookings.find((b) => b.id === id);
  const change = (id: string, from: ClinicBooking["status"][], patch: Partial<ClinicBooking>) => {
    const b = find(id);
    if (!b || !from.includes(b.status)) throw new Error("NOT_FOUND");
    Object.assign(b, patch);
  };
  const needs = (...allowed: ClinicRole[]) => {
    if (!allowed.includes(role)) throw new Error("FORBIDDEN");
  };
  const owner = () => needs("owner");

  return {
    getRoles: async () => [{ partnerId: "p1", role }],
    listBookings: async (_pid, q = {}) => bookings.filter((b) => !q.status || b.status === q.status).map((b) => ({ ...b })),
    confirm: async (_p, id, note) => change(id, ["requested"], { status: "confirmed", reply: note, answeredAt: iso(now()) }),
    decline: async (_p, id, note) => change(id, ["requested"], { status: "declined", reply: note, answeredAt: iso(now()), linkId: undefined }),
    propose: async (_p, id, slotStart) => change(id, ["requested"], { status: "proposed_other_time", requestedStart: find(id)?.slotStart, slotStart, answeredAt: iso(now()) }),
    cancel: async (_p, id) => change(id, ["confirmed"], { status: "cancelled_by_clinic", linkId: undefined }),
    attendance: async (_p, id, a) => change(id, ["confirmed"], { status: a === "came" ? "completed" : "no_show" }),
    block: async (_p, id, blocked) => {
      needs("owner", "doctor");
      change(id, bookings.map((b) => b.status), { patientBlocked: blocked });
    },
    listBlocks: async (): Promise<VisitBlock[]> => bookings.filter((b) => b.patientBlocked).map((b) => ({ id: `bl-${b.id}`, bookingId: b.id, patientName: b.patientName, blockedAt: at(0) })),
    getBrief: async (_p, bookingId) => {
      const b = find(bookingId);
      // Only while the share is valid (a link id on the booking), as the server answers; 404 reads as null.
      if (!b?.linkId) return null;
      return {
        reason: ["Cough", "Tiredness"],
        medicines: ["Metformin 500 mg tablet"],
        conditions: [],
        allergies: [],
        allergiesNoneKnown: true,
        results: [{ name: "HbA1c", value: "7.9 %", range: "4-5.6 %", date: "12 Mar 2026" }],
        done: ["HbA1c (12 Mar 2026)"],
        pending: ["Follow-up date written: 12 Apr 2026"],
        questions: ["Do I need a chest X-ray?"],
      };
    },
    getProfile: async () => ({ ...profile, languages: [...profile.languages] }),
    putProfile: async (_p, p) => {
      owner();
      profile = { ...p, languages: [...p.languages] };
    },
    getSettings: async () => ({ ...settings }),
    putSettings: async (_p, s) => {
      needs("owner", "doctor");
      settings = { ...s };
    },
    getAvailability: async () => windows.map((w) => ({ ...w })),
    putAvailability: async (_p, w) => {
      needs("owner", "doctor");
      windows = w.map((x) => ({ ...x }));
    },
    getClosures: async () => [...closures],
    setClosure: async (_p, day, closed) => {
      closures = closed ? [...new Set([...closures, day])].sort() : closures.filter((d) => d !== day);
      const key = (s: string) => new Date(s).toLocaleDateString("en-CA", { timeZone: "Asia/Kolkata" });
      return { affectedBookings: bookings.filter((b) => ["requested", "confirmed", "proposed_other_time"].includes(b.status) && key(b.slotStart) === day).length };
    },
    getClinicSlots: async () => {
      const first = today.getTime() + 26 * HOUR;
      return Array.from({ length: 6 }, (_, i) => ({ start: iso(first + i * 15 * MIN), end: iso(first + (i + 1) * 15 * MIN), held: i === 1 ? 1 : 0, capacity: settings.capacity }));
    },
    listMembers: async () => (owner(), members.map((m) => ({ ...m }))),
    setMemberRole: async (_p, userId, r) => {
      owner();
      if (members.filter((m) => m.role === "owner").length === 1 && members.find((m) => m.userId === userId)?.role === "owner" && r !== "owner") throw new Error("last_owner");
      members = members.map((m) => (m.userId === userId ? { ...m, role: r } : m));
    },
    removeMember: async (_p, userId) => {
      owner();
      const target = members.find((m) => m.userId === userId);
      if (target?.role === "owner" && members.filter((m) => m.role === "owner").length === 1) throw new Error("last_owner");
      members = members.filter((m) => m.userId !== userId);
    },
    listInvites: async () => (owner(), invites.map((i) => ({ ...i }))),
    createInvite: async (_p, email, r) => {
      owner();
      const id = `inv${nextId++}`;
      invites = [...invites, { id, email: email.toLowerCase(), role: r, createdAt: iso(now()), expiresAt: iso(now() + 14 * 24 * HOUR) }];
      return id;
    },
    deleteInvite: async (_p, id) => {
      owner();
      invites = invites.filter((i) => i.id !== id);
    },
    listNotices: async (opts = {}) => ({ items: notices.filter((n) => !opts.unreadOnly || !n.read).map((n) => ({ ...n })), unread: notices.filter((n) => !n.read).length }),
    markNoticesRead: async (ids) => {
      notices = notices.map((n) => (ids.includes(n.id) ? { ...n, read: true } : n));
    },
    markAllNoticesRead: async () => {
      notices = notices.map((n) => ({ ...n, read: true }));
    },
    adminBookingHealth: async (days = 30) => ({
      days,
      clinics: [{ partnerId: "p1", clinicLabel: "Sample Clinic", requests: 10, answeredWithin24h: 7, unanswered: 2, confirmed: 5, declined: 1, cancelled: 1, expired: 2, completed: 3, noShow: 1 }],
    }),
    adminAddMember: async () => undefined,
    adminSetPlan: async () => undefined,
  };
}
