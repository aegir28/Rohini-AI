import { beforeEach, describe, expect, it } from "vitest";
import { createHttpApi, createHttpClient } from "@/lib/api/http";
import { mockApi } from "@/mocks/mock-api";

/** What the app sends and reads for opening hours, open slots and attendance (the wire), and the same behaviour offline. */
function wire(reply: (url: string, init: RequestInit) => Response) {
  const calls: { method?: string; url: string; body?: unknown }[] = [];
  const client = createHttpClient({
    baseUrl: "http://api.test",
    newRequestId: () => "req_sent",
    fetchImpl: (async (url: string, init: RequestInit) => {
      calls.push({ method: init.method, url, body: init.body ? JSON.parse(String(init.body)) : undefined });
      return reply(url, init);
    }) as typeof fetch,
  });
  return { api: createHttpApi(client), calls };
}
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

describe("the wire", () => {
  it("reads the schedule, and an empty one is not custom", async () => {
    const { api, calls } = wire(() => json({ rows: [{ weekday: 0, slot: "morning", capacity: 8 }], custom: true }));
    expect(await api.getClinicSchedule("p1")).toEqual({ rows: [{ weekday: 0, slot: "morning", capacity: 8 }], custom: true });
    expect(calls[0]).toMatchObject({ method: "GET", url: "http://api.test/api/v1/clinic/p1/schedule" });
    expect(await wire(() => json({ rows: [], custom: false })).api.getClinicSchedule("p1")).toEqual({ rows: [], custom: false });
  });

  it("refuses a schedule answer with an unknown field or a bad part of the day", async () => {
    await expect(wire(() => json({ rows: [], custom: false, extra: 1 })).api.getClinicSchedule("p1")).rejects.toThrow();
    await expect(wire(() => json({ rows: [{ weekday: 0, slot: "night", capacity: 1 }], custom: true })).api.getClinicSchedule("p1")).rejects.toThrow();
  });

  it("saves the schedule with PUT and resets it with an empty list", async () => {
    const { api, calls } = wire(() => new Response(null, { status: 204 }));
    await api.setClinicSchedule("p1", [{ weekday: 6, slot: "evening", capacity: 0 }]);
    await api.setClinicSchedule("p1", []);
    expect(calls).toEqual([
      { method: "PUT", url: "http://api.test/api/v1/clinic/p1/schedule", body: { rows: [{ weekday: 6, slot: "evening", capacity: 0 }] } },
      { method: "PUT", url: "http://api.test/api/v1/clinic/p1/schedule", body: { rows: [] } },
    ]);
  });

  it("reads open slots as yes or no only", async () => {
    const { api, calls } = wire(() => json({ days: [{ date: "2026-11-20", morning: true, afternoon: false, evening: true }] }));
    expect(await api.getClinicOpenSlots("CLINIC A1")).toEqual([{ date: "2026-11-20", morning: true, afternoon: false, evening: true }]);
    expect(calls[0]!.url).toBe("http://api.test/api/v1/clinic/slots?code=CLINIC%20A1");
    await expect(wire(() => json({ days: [{ date: "2026-11-20", morning: 3, afternoon: false, evening: true }] })).api.getClinicOpenSlots("C")).rejects.toThrow();
  });

  it("marks attendance and reads it on the clinic list only when present", async () => {
    const { api, calls } = wire(() => new Response(null, { status: 204 }));
    await api.markClinicAppointmentAttendance("p1", "r1", "no_show");
    expect(calls[0]).toEqual({ method: "POST", url: "http://api.test/api/v1/clinic/p1/appointments/r1/attendance", body: { attendance: "no_show" } });
    const row = { id: "r1", date: "2026-11-20", slot: "morning", is_new_patient: false, status: "confirmed", created_at: "2026-11-19T10:00:00Z" };
    const list = await wire(() => json({ items: [{ ...row, attendance: "came" }, row] })).api.getClinicAppointments("p1");
    expect(list[0]!.attendance).toBe("came");
    expect(list[1]!.attendance).toBeUndefined();
  });
});

const day = (offset: number) => {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
};

describe("the demo (offline) mock", () => {
  beforeEach(async () => {
    await mockApi.setClinicSchedule("clinic-demo", []);
  });

  it("is open every day until a schedule is set, and shows 14 days", async () => {
    expect(await mockApi.getClinicSchedule("clinic-demo")).toEqual({ rows: [], custom: false });
    const days = await mockApi.getClinicOpenSlots("DEMOCLINIC");
    expect(days).toHaveLength(14);
    expect(days.every((d) => d.morning && d.afternoon && d.evening)).toBe(true);
    await expect(mockApi.getClinicOpenSlots("NOSUCH")).rejects.toThrow("NOT_FOUND");
  });

  it("closes the parts a schedule closes, and a request into a closed part is a plain 409", async () => {
    const weekday = (new Date().getDay() + 6) % 7;
    // open only the evening of today's weekday
    await mockApi.setClinicSchedule("clinic-demo", [{ weekday, slot: "evening", capacity: 1 }]);
    const [today] = await mockApi.getClinicOpenSlots("DEMOCLINIC");
    expect(today).toEqual({ date: day(0), morning: false, afternoon: false, evening: true });
    await expect(mockApi.requestAppointment({ code: "DEMOCLINIC", date: day(0), slot: "morning" })).rejects.toMatchObject({ status: 409 });
    await mockApi.requestAppointment({ code: "DEMOCLINIC", date: day(0), slot: "evening" });
    // capacity 1 is now used up
    const after = (await mockApi.getClinicOpenSlots("DEMOCLINIC"))[0]!;
    expect(after.evening).toBe(false);
    await expect(mockApi.requestAppointment({ code: "DEMOCLINIC", date: day(0), slot: "evening" })).rejects.toMatchObject({ status: 409 });
  });

  it("marks attendance only for a confirmed appointment whose day has come", async () => {
    const id = await mockApi.requestAppointment({ code: "DEMOCLINIC", date: day(0), slot: "morning" });
    await expect(mockApi.markClinicAppointmentAttendance("clinic-demo", id, "came")).rejects.toThrow("NOT_FOUND"); // not confirmed yet
    await mockApi.decideClinicAppointment("clinic-demo", id, "confirmed");
    await mockApi.markClinicAppointmentAttendance("clinic-demo", id, "no_show");
    const mine = (await mockApi.getClinicAppointments("clinic-demo")).find((a) => a.id === id);
    expect(mine?.attendance).toBe("no_show");
    await expect(mockApi.markClinicAppointmentAttendance("other", id, "came")).rejects.toThrow("NOT_FOUND");
  });
});
