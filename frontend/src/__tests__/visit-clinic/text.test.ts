import { readFileSync, readdirSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { join } from "node:path";
import { describe, expect, it } from "vitest";
import { VISIT_CLINIC, tvc } from "@/i18n/visit-clinic-text";

const DEVANAGARI = /[ऀ-ॿ]/;
const LETTERS = /[A-Za-z]{3,}/;
const vars = (s: string) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort().join();
const entries = Object.entries(VISIT_CLINIC);

describe("Hindi and Hinglish catalogue", () => {
  it("has English, Hindi and Hinglish for every key, none empty", () => {
    const empty = entries.filter(([, v]) => !v.en?.trim() || !v.hi?.trim() || !v.hinglish?.trim()).map(([k]) => k);
    expect(empty).toEqual([]);
  });
  it("writes Hindi in Devanagari wherever the English has words (Rohini AI may stay Latin)", () => {
    const notHindi = entries.filter(([, v]) => LETTERS.test(v.en.replace(/\{[^}]*\}/g, "").replace(/Rohini AI/g, "")) && !DEVANAGARI.test(v.hi)).map(([k]) => k);
    expect(notHindi).toEqual([]);
  });
  it("keeps every {placeholder} of the English text in Hindi and Hinglish, no more and no fewer", () => {
    const wrong = entries.filter(([, v]) => vars(v.en) !== vars(v.hi) || vars(v.en) !== vars(v.hinglish)).map(([k]) => k);
    expect(wrong).toEqual([]);
  });
  it("speaks Hindi, Hinglish and English", () => {
    expect(tvc("vc.approve", {}, "hi")).toBe(VISIT_CLINIC["vc.approve"].hi);
    expect(tvc("vc.approve", {}, "hinglish")).toBe(VISIT_CLINIC["vc.approve"].hinglish);
    expect(tvc("vc.queue.count", { n: 3 })).toBe("3 requests waiting");
    expect(tvc("vc.queue.count", { n: 3 }, "hi")).toContain("3");
    expect(tvc("vc.nope")).toBe("vc.nope");
  });
});

/** Every key a screen asks for exists, including the ones built from data. */
describe("every text key the clinic screens use exists", () => {
  const dir = (p: string) => fileURLToPath(new URL(p, import.meta.url));
  const files = [
    ...readdirSync(dir("../../components/clinic-v2")).map((f) => join(dir("../../components/clinic-v2"), f)),
    dir("../../components/admin/booking-health.tsx"),
  ];
  const source = files.map((f) => readFileSync(f, "utf8")).join("\n");
  it("finds every literal key", () => {
    const literal = [...source.matchAll(/["'`](vc\.[A-Za-z0-9_.]+)["'`]/g)].map((m) => m[1]);
    expect(literal.length).toBeGreaterThan(80);
    expect([...new Set(literal)].filter((k) => !(k in VISIT_CLINIC))).toEqual([]);
  });
  it("finds every key built from data", () => {
    const built = [
      ...["requested", "confirmed", "declined", "proposed_other_time", "cancelled_by_patient", "cancelled_by_clinic", "expired", "completed", "no_show"].map((s) => `vc.status.${s}`),
      ...["owner", "doctor", "staff"].map((r) => `vc.role.${r}`),
      ...["female", "male", "other"].map((s) => `vc.sex.${s}`),
      ...[0, 1, 2, 3, 4, 5, 6].map((d) => `vc.day.${d}`),
      ...["monSat2", "monFri1", "everyMorning"].map((p) => `vc.av.preset.${p}`),
      ...["order", "overlap", "tooMany"].map((p) => `vc.av.problem.${p}`),
      ...["new_request", "proposal_accepted", "proposal_declined", "cancelled_by_patient", "expired", "share_revoked"].map((t) => `vc.nt.type.${t}`),
      ...["availability", "team", "profile", "billing", "blocks"].map((p) => `vc.set.${p}`),
      ...["today", "calendar", "patients", "notices", "settings"].map((t) => `vc.nav.${t}`),
      ...["solo_doctor", "clinic", "hospital"].map((t) => `vc.ad.tier.${t}`),
      ...["active", "cancelled"].map((t) => `vc.ad.status.${t}`),
    ];
    expect(built.filter((k) => !(k in VISIT_CLINIC))).toEqual([]);
  });
});

describe("what the words may not say", () => {
  const en = entries.map(([k, v]) => [k, v.en] as const);
  it("makes no claim of time saved, ranking, rating or leaderboard (the owner view may say it is NOT a ranking)", () => {
    const bad = en.filter(([k, t]) => /time saved|minutes saved|saves? time|leaderboard|top clinic|best clinic|rated|\bstars?\b/i.test(t) || (/ranking/i.test(t) && !/not a/i.test(t)) || (/\brating/i.test(t) && k !== "none")).map(([k]) => k);
    expect(bad).toEqual([]);
  });
  it("has no WhatsApp and no payment wording, and never calls the AI a doctor", () => {
    const all = entries.flatMap(([, v]) => [v.en, v.hi, v.hinglish]).join("\n");
    expect(all).not.toMatch(/whatsapp|razorpay|\bupi\b|card number/i);
    expect(all).not.toMatch(/AI (doctor|physician)|Rohini AI (is|as) a doctor/i);
    expect(tvc("vc.brief.intro")).toMatch(/does not diagnose or advise treatment/);
  });
  it("tells the clinic not to type health details where a note is typed", () => {
    expect(tvc("vc.noHealth")).toMatch(/health details/);
  });
});
