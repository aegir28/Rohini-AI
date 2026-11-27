import { describe, expect, it } from "vitest";
import { NOTICE_TEXT, renderNotice } from "@/i18n/notice-text";
import { whenLabel } from "@/features/visit/time";
import { decodeBookings, decodeNotices } from "@/lib/api/http/visit-patient";
import { decodeNotices as decodeClinicNotices } from "@/lib/api/visit-clinic-wire";

const AT = "2026-12-01T04:30:00+00:00";
const base = { type: "confirmed", title: "Appointment confirmed", body: "City Clinic confirmed your request for 01 Dec, 10:00." };

describe("notices written in the person's language", () => {
  it("writes title and body from the type and params, in Hindi and Hinglish", () => {
    const hi = renderNotice({ ...base, params: { clinic: "City Clinic", at: AT } }, "patient", "hi", whenLabel);
    expect(hi.title).toBe("अपॉइंटमेंट पक्का हुआ");
    expect(hi.body).toContain("City Clinic");
    expect(hi.body).toContain("10:00 AM");
    expect(hi.body).not.toMatch(/confirmed your request/);
    const hing = renderNotice({ ...base, params: { clinic: "City Clinic", at: AT } }, "patient", "hinglish", whenLabel);
    expect(hing.body).toMatch(/^City Clinic ne /);
    const en = renderNotice({ ...base, params: { clinic: "City Clinic", at: AT } }, "patient", "en", whenLabel);
    expect(en.body).toMatch(/^City Clinic confirmed your request for .*10:00 AM\.$/);
  });
  it("uses the server's English body only as the fallback (no params, or a type it does not know)", () => {
    expect(renderNotice(base, "patient", "hi", whenLabel).body).toBe(base.body);
    expect(renderNotice({ ...base, params: { at: AT } }, "patient", "hi", whenLabel).body).toBe(base.body); // needs the clinic too
    const unknown = renderNotice({ type: "something_new", title: "T", body: "B", params: { clinic: "C", at: AT } }, "patient", "hi", whenLabel);
    expect(unknown).toEqual({ title: "T", body: "B" });
    // the title is still localised while the body falls back
    expect(renderNotice(base, "patient", "hi", whenLabel).title).toBe("अपॉइंटमेंट पक्का हुआ");
  });
  it("covers every notice type that reaches each side, with the same {placeholders} in every language and no banned words", () => {
    for (const type of ["confirmed", "declined", "proposed_other_time", "cancelled_by_clinic", "expired"]) expect(NOTICE_TEXT[`patient.${type}.title`], type).toBeTruthy();
    for (const type of ["new_request", "rescheduled", "proposal_accepted", "proposal_declined", "cancelled_by_patient", "expired"]) expect(NOTICE_TEXT[`clinic.${type}.body`], type).toBeTruthy();
    for (const [key, e] of Object.entries(NOTICE_TEXT)) {
      const holes = (s: string) => (s.match(/\{\w+\}/g) ?? []).sort().join(",");
      expect(holes(e.hi), key).toBe(holes(e.en));
      expect(holes(e.hinglish), key).toBe(holes(e.en));
      expect(`${e.en} ${e.hi} ${e.hinglish}`, key).not.toMatch(/diagnos|prescrib|payment|whatsapp|http/i);
      expect(e.en, key).not.toMatch(/\{(name|patient|age|sex)\}/); // a notice never takes a patient detail
    }
  });
});

describe("the wire carries the new fields, optional means absent", () => {
  it("reads clinic_code, clinic_address and notice params for the patient", () => {
    const b = decodeBookings({
      items: [{ id: "b", clinic_label: "C", slot_start: AT, slot_end: AT, status: "confirmed", expires_at: AT, share_brief: true, share_contact: false, share_active: true, created_at: "2026-11-30", clinic_code: "CLINICA1", clinic_address: "12 Example Road" }],
    });
    expect(b[0]).toMatchObject({ clinicCode: "CLINICA1", clinicAddress: "12 Example Road" });
    const n = decodeNotices({ items: [{ id: "n", audience: "patient", type: "rescheduled", title: "t", body: "b", deep_link: "/appointments", created_at: AT, read: false, params: { clinic: "C", at: AT } }], unread: 1 });
    expect(n.items[0]!.params).toEqual({ clinic: "C", at: AT });
    expect(() => decodeNotices({ items: [{ id: "n", audience: "patient", type: "confirmed", title: "t", body: "b", deep_link: "/x", created_at: AT, read: false, params: { name: "Asha" } }], unread: 0 })).toThrow();
  });
  it("reads the same on the clinic side", () => {
    const n = decodeClinicNotices({ items: [{ id: "n", audience: "clinic", partner_id: "p", type: "rescheduled", title: "t", body: "b", deep_link: "/clinic", created_at: AT, read: false, params: { at: AT } }], unread: 1 });
    expect(n.items[0]!.params).toEqual({ at: AT });
  });
});
