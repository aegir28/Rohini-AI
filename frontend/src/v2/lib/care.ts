import { z } from "zod/mini";
import { effectiveApiMode } from "@/lib/environment";
import { PatientApiError } from "./api";
import { call } from "./http";

/**
 * Finding a doctor near the person, booking, and the clinic's side: its appointment requests and the short doctor brief
 * it can read once it accepts one. Kept apart from the patient API: none of it touches a model, so none of it uses AI
 * credits. The in-browser demo keeps everything in localStorage, and its account is both a patient and a clinic member,
 * so the whole loop (book, accept, read the brief) can be tried in one browser.
 */

export type Slot = "morning" | "afternoon" | "evening";
export type DoctorMatch = "best" | "general" | "other";
export type AppointmentStatus =
  | "requested"
  | "confirmed"
  | "declined"
  | "cancelled"
  | "expired";

export interface NearbyDoctor {
  id: string;
  code: string;
  label: string;
  kind: "hospital" | "clinic" | "lab" | "doctor";
  city: string | null;
  specialty: string | null;
  phone: string | null;
  distanceKm: number;
  featured: boolean;
  match: DoctorMatch;
}
export interface DoctorsNear {
  suggested: string[];
  runId: string | null;
  /** Set for a search around the person's location. */
  radiusKm: number | null;
  /** Set for a search by city (no location shared): distances are then not known. */
  city: string | null;
  doctors: NearbyDoctor[];
}
/** Where to search: around the person's location, or in a city they chose. */
export type NearQuery =
  | { lat: number; lng: number; radiusKm: number }
  | { city: string };
export interface PartnerCity {
  city: string;
  partners: number;
}
export interface SlotDay {
  date: string;
  morning: boolean;
  afternoon: boolean;
  evening: boolean;
}
export interface MyAppointment {
  id: string;
  clinicLabel: string;
  clinicPhone: string | null;
  date: string;
  slot: Slot;
  status: AppointmentStatus;
  reply: string | null;
}
export interface MyClinic {
  id: string;
  label: string;
  accepting: boolean;
}
export interface ClinicAppointment {
  id: string;
  date: string;
  slot: Slot;
  patientLabel: string | null;
  isNewPatient: boolean;
  status: AppointmentStatus;
  reply: string | null;
  /** True when the patient attached their Rohini report: a brief is available once the clinic accepts. */
  hasCase: boolean;
}
export interface DoctorBrief {
  patient: string | null;
  visit: { date: string; slot: Slot } | null;
  urgent: boolean;
  warningSigns: string[];
  problems: string[];
  symptoms: string[];
  duration: string | null;
  abnormalResults: string[];
  normalResultsCount: number;
  imaging: string[];
  medicines: string[];
  treatmentSoFar: string[];
  testsDone: string[];
  testsPending: string[];
  flags: string[];
  missing: string[];
  patientQuestions: string[];
  referredFor: string | null;
  caveat: string;
}
export interface BookInput {
  profileId: string;
  code: string;
  date: string;
  slot: Slot;
  label?: string;
  /** Both or neither: the report to share with the clinic. */
  caseId?: string;
  runId?: string;
}

export interface CareApi {
  doctorsNear(
    profileId: string,
    caseId: string,
    where: NearQuery,
  ): Promise<DoctorsNear>;
  cities(): Promise<PartnerCity[]>;
  openSlots(code: string): Promise<SlotDay[]>;
  book(input: BookInput): Promise<{ id: string }>;
  myAppointments(): Promise<MyAppointment[]>;
  cancel(id: string): Promise<void>;
  myClinics(): Promise<MyClinic[]>;
  clinicAppointments(partnerId: string): Promise<ClinicAppointment[]>;
  decide(
    partnerId: string,
    id: string,
    status: "confirmed" | "declined",
    reply?: string,
  ): Promise<void>;
  brief(partnerId: string, id: string): Promise<DoctorBrief>;
}

export const SLOT_LABEL: Record<Slot, string> = {
  morning: "Morning",
  afternoon: "Afternoon",
  evening: "Evening",
};
export const DEFAULT_RADIUS_KM = 10;
export const WIDER_RADIUS_KM = 25;

// ── wire decoding ────────────────────────────────────────────────────────────────────────────────────────────
const enc = encodeURIComponent;
const opt = <T extends z.core.SomeType>(t: T) => z.optional(t);
const lines = z._default(z.array(z.string()), []);
const SlotW = z.enum(["morning", "afternoon", "evening"]);
const StatusW = z.enum([
  "requested",
  "confirmed",
  "declined",
  "cancelled",
  "expired",
]);

const CitiesW = z.object({
  cities: z._default(
    z.array(z.object({ city: z.string(), partners: z.int() })),
    [],
  ),
});
const NearW = z.object({
  suggested: z._default(z.array(z.string()), []),
  run_id: opt(z.string()),
  radius_km: opt(z.number()),
  city: opt(z.string()),
  doctors: z._default(
    z.array(
      z.object({
        id: z.string(),
        code: z.string(),
        label: z.string(),
        kind: z.enum(["hospital", "clinic", "lab", "doctor"]),
        city: opt(z.string()),
        specialty: opt(z.string()),
        phone: opt(z.string()),
        featured: z.boolean(),
        distance_km: z.number(),
        match: z.enum(["best", "general", "other"]),
      }),
    ),
    [],
  ),
});
const SlotsW = z.object({
  days: z._default(
    z.array(
      z.object({
        date: z.string(),
        morning: z.boolean(),
        afternoon: z.boolean(),
        evening: z.boolean(),
      }),
    ),
    [],
  ),
});
const MineW = z.object({
  items: z._default(
    z.array(
      z.object({
        id: z.string(),
        clinic_label: z.string(),
        clinic_phone: opt(z.string()),
        date: z.string(),
        slot: SlotW,
        status: StatusW,
        reply: opt(z.string()),
      }),
    ),
    [],
  ),
});
const ClinicsW = z.object({
  clinics: z._default(
    z.array(
      z.object({ id: z.string(), label: z.string(), accepting: z.boolean() }),
    ),
    [],
  ),
});
const ClinicApptW = z.object({
  items: z._default(
    z.array(
      z.object({
        id: z.string(),
        date: z.string(),
        slot: SlotW,
        patient_label: opt(z.string()),
        is_new_patient: z.boolean(),
        status: StatusW,
        reply: opt(z.string()),
        link_id: opt(z.string()),
      }),
    ),
    [],
  ),
});
const BriefW = z.object({
  patient: opt(z.string()),
  visit: opt(z.object({ date: z.string(), slot: SlotW })),
  urgent: z.boolean(),
  warning_signs: lines,
  problems: lines,
  symptoms: lines,
  duration: opt(z.string()),
  abnormal_results: lines,
  normal_results_count: z._default(z.int(), 0),
  imaging: lines,
  medicines: lines,
  treatment_so_far: lines,
  tests_done: lines,
  tests_pending: lines,
  flags: lines,
  missing: lines,
  patient_questions: lines,
  referred_for: opt(z.string()),
  caveat: z.string(),
});

export const decodeBrief = (w: unknown): DoctorBrief => {
  const b = BriefW.parse(w);
  return {
    patient: b.patient ?? null,
    visit: b.visit ?? null,
    urgent: b.urgent,
    warningSigns: b.warning_signs,
    problems: b.problems,
    symptoms: b.symptoms,
    duration: b.duration ?? null,
    abnormalResults: b.abnormal_results,
    normalResultsCount: b.normal_results_count,
    imaging: b.imaging,
    medicines: b.medicines,
    treatmentSoFar: b.treatment_so_far,
    testsDone: b.tests_done,
    testsPending: b.tests_pending,
    flags: b.flags,
    missing: b.missing,
    patientQuestions: b.patient_questions,
    referredFor: b.referred_for ?? null,
    caveat: b.caveat,
  };
};

export function createHttpCareApi(): CareApi {
  return {
    async doctorsNear(profileId, caseId, where) {
      const query =
        "city" in where
          ? { city: where.city }
          : {
              lat: where.lat.toFixed(5),
              lng: where.lng.toFixed(5),
              radius_km: String(where.radiusKm),
            };
      const w = NearW.parse(
        await call("GET", `/cases/${enc(caseId)}/doctors-nearby`, {
          profileId,
          query,
        }),
      );
      return {
        suggested: w.suggested,
        runId: w.run_id ?? null,
        radiusKm: w.radius_km ?? null,
        city: w.city ?? null,
        doctors: w.doctors.map((d) => ({
          id: d.id,
          code: d.code,
          label: d.label,
          kind: d.kind,
          city: d.city ?? null,
          specialty: d.specialty ?? null,
          phone: d.phone ?? null,
          distanceKm: d.distance_km,
          featured: d.featured,
          match: d.match,
        })),
      };
    },
    async cities() {
      return CitiesW.parse(await call("GET", "/partners/cities")).cities;
    },
    async openSlots(code) {
      return SlotsW.parse(
        await call("GET", "/clinic/slots", { query: { code } }),
      ).days;
    },
    async book(i) {
      const body = {
        code: i.code,
        date: i.date,
        slot: i.slot,
        consent: true,
        ...(i.label ? { label: i.label } : {}),
        ...(i.caseId && i.runId ? { case_id: i.caseId, run_id: i.runId } : {}),
      };
      return z
        .object({ id: z.string() })
        .parse(
          await call("POST", "/appointments", { profileId: i.profileId, body }),
        );
    },
    async myAppointments() {
      return MineW.parse(await call("GET", "/appointments")).items.map((a) => ({
        id: a.id,
        clinicLabel: a.clinic_label,
        clinicPhone: a.clinic_phone ?? null,
        date: a.date,
        slot: a.slot,
        status: a.status,
        reply: a.reply ?? null,
      }));
    },
    async cancel(id) {
      await call("POST", `/appointments/${enc(id)}/cancel`);
    },
    async myClinics() {
      return ClinicsW.parse(await call("GET", "/clinic/me")).clinics;
    },
    async clinicAppointments(partnerId) {
      return ClinicApptW.parse(
        await call("GET", `/clinic/${enc(partnerId)}/appointments`),
      ).items.map((a) => ({
        id: a.id,
        date: a.date,
        slot: a.slot,
        patientLabel: a.patient_label ?? null,
        isNewPatient: a.is_new_patient,
        status: a.status,
        reply: a.reply ?? null,
        hasCase: !!a.link_id,
      }));
    },
    async decide(partnerId, id, status, reply) {
      await call(
        "POST",
        `/clinic/${enc(partnerId)}/appointments/${enc(id)}/decision`,
        {
          body: {
            status,
            ...(reply?.trim() ? { reply: reply.trim().slice(0, 200) } : {}),
          },
        },
      );
    },
    async brief(partnerId, id) {
      return decodeBrief(
        await call(
          "GET",
          `/clinic/${enc(partnerId)}/appointments/${enc(id)}/brief`,
        ),
      );
    },
  };
}

// ── the in-browser demo ──────────────────────────────────────────────────────────────────────────────────────
const MOCK_KEY = "rhmock.care.v1";
const DEMO_CLINIC: MyClinic = {
  id: "demo-clinic",
  label: "Demo Heart & Family Clinic",
  accepting: true,
};
const DEMO_DOCTORS: Omit<NearbyDoctor, "match">[] = [
  {
    id: "d1",
    code: "DEMOHEART1",
    label: "Demo Heart & Family Clinic",
    kind: "clinic",
    city: "Indore",
    specialty: "Heart care",
    phone: "+910000000001",
    distanceKm: 2.4,
    featured: false,
  },
  {
    id: "d2",
    code: "DEMOGP01",
    label: "Demo Family Physician",
    kind: "doctor",
    city: "Indore",
    specialty: "General Physician",
    phone: "+910000000002",
    distanceKm: 0.9,
    featured: false,
  },
  {
    id: "d3",
    code: "DEMOSKIN1",
    label: "Demo Skin Centre",
    kind: "clinic",
    city: "Indore",
    specialty: "Dermatology",
    phone: null,
    distanceKm: 1.6,
    featured: true,
  },
  {
    id: "d4",
    code: "DEMOHOSP1",
    label: "Demo City Hospital",
    kind: "hospital",
    city: "Indore",
    specialty: "Heart care",
    phone: "+910000000004",
    distanceKm: 8.7,
    featured: true,
  },
  {
    id: "d5",
    code: "DEMOFAR01",
    label: "Demo Bone & Joint Clinic",
    kind: "clinic",
    city: "Indore",
    specialty: "Orthopedics",
    phone: null,
    distanceKm: 17.2,
    featured: false,
  },
];
/** A fictional brief, the same shape the server builds from a real report. */
export const DEMO_BRIEF: DoctorBrief = {
  patient: "54 y, Male",
  visit: null,
  urgent: false,
  warningSigns: [],
  problems: ["Hypertension"],
  symptoms: ["Chest discomfort on exertion", "Heart beats fast"],
  duration: "about 14 days",
  abnormalResults: [
    "Total Cholesterol: 238 mg/dL (H; ref 0-200) · 2026-10-01",
    "LDL Cholesterol: 158 mg/dL (H; ref 0-100) · 2026-10-01",
    "Triglycerides: 190 mg/dL (H; ref 0-150) · 2026-10-01",
  ],
  normalResultsCount: 4,
  imaging: [
    "ECG report 2026-09-30: sinus rhythm, rate 82 per minute, no acute ST change",
    "Echo report: normal chamber sizes, ejection fraction 60 percent",
  ],
  medicines: [
    "Atorvastatin 20 mg 0-0-1",
    "Aspirin 75 mg 0-1-0",
    "Amlodipine 5 mg 1-0-0",
  ],
  treatmentSoFar: [
    "2026-09-30: Seen at a clinic by a previous doctor; review after 2 weeks with reports",
  ],
  testsDone: ["ECG", "Echocardiogram", "Lipid profile"],
  testsPending: ["Treadmill test advised; no result in the records"],
  flags: [],
  missing: ["No written follow-up plan was found."],
  patientQuestions: [
    "Chest discomfort on exertion has lasted 14 days despite Amlodipine and Aspirin. What could explain it?",
    "Could my raised cholesterol point to something that needs treatment?",
  ],
  referredFor:
    "Heart doctor: Chest discomfort with heart tests or heart medicines is followed up by a heart doctor.",
  caveat:
    "Prepared by Rohini AI from records the patient uploaded and agreed to share. AI-assisted extraction: verify against the original documents. Not a diagnosis. Confirm allergies, medicines and history with the patient.",
};

interface MockAppt {
  id: string;
  code: string;
  clinicLabel: string;
  date: string;
  slot: Slot;
  status: AppointmentStatus;
  reply: string | null;
  label: string | null;
  hasCase: boolean;
}
const load = (): MockAppt[] => {
  try {
    return JSON.parse(localStorage.getItem(MOCK_KEY) ?? "[]") as MockAppt[];
  } catch {
    return [];
  }
};
const save = (a: MockAppt[]) =>
  localStorage.setItem(MOCK_KEY, JSON.stringify(a));
const wait = (ms = 250) => new Promise((r) => setTimeout(r, ms));
const isoDay = (offset: number) => {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return d.toISOString().slice(0, 10);
};
const demoMatch = (specialty: string | null): DoctorMatch =>
  /heart/i.test(specialty ?? "")
    ? "best"
    : /general|family|physician/i.test(specialty ?? "")
      ? "general"
      : "other";
const ORDER: Record<DoctorMatch, number> = { best: 0, general: 1, other: 2 };

export function createMockCareApi(): CareApi {
  return {
    async doctorsNear(_p, caseId, where) {
      await wait(400);
      const byCity = "city" in where;
      const doctors = DEMO_DOCTORS.filter((d) =>
        byCity
          ? (d.city ?? "").toLowerCase() === where.city.trim().toLowerCase()
          : d.distanceKm <= where.radiusKm,
      )
        .map((d) => ({ ...d, match: demoMatch(d.specialty) }))
        .sort(
          (a, b) =>
            ORDER[a.match] - ORDER[b.match] ||
            Number(b.featured) - Number(a.featured) ||
            a.distanceKm - b.distanceKm,
        );
      return {
        suggested: ["Heart doctor"],
        runId: `demo-run-${caseId}`,
        radiusKm: byCity ? null : where.radiusKm,
        city: byCity ? where.city.trim() : null,
        doctors: byCity
          ? doctors.map((d) => ({ ...d, distanceKm: 0 }))
          : doctors,
      };
    },
    async cities() {
      await wait(150);
      return [{ city: "Indore", partners: DEMO_DOCTORS.length }];
    },
    async openSlots() {
      await wait();
      return Array.from({ length: 14 }, (_, i) => ({
        date: isoDay(i),
        morning: i > 0,
        afternoon: true,
        evening: i % 6 !== 5,
      }));
    },
    async book(i) {
      await wait();
      const all = load();
      if (all.filter((a) => a.status === "requested").length >= 5)
        throw new PatientApiError(
          409,
          "CONFLICT",
          "You already have five requests waiting for an answer.",
        );
      const doc = DEMO_DOCTORS.find((d) => d.code === i.code);
      const id = `appt-${Date.now()}`;
      all.unshift({
        id,
        code: i.code,
        clinicLabel: doc?.label ?? "Clinic",
        date: i.date,
        slot: i.slot,
        status: "requested",
        reply: null,
        label: i.label ?? null,
        hasCase: !!(i.caseId && i.runId),
      });
      save(all);
      return { id };
    },
    async myAppointments() {
      await wait();
      return load().map((a) => ({
        id: a.id,
        clinicLabel: a.clinicLabel,
        clinicPhone: DEMO_DOCTORS.find((d) => d.code === a.code)?.phone ?? null,
        date: a.date,
        slot: a.slot,
        status: a.status,
        reply: a.reply,
      }));
    },
    async cancel(id) {
      await wait();
      save(
        load().map((a) =>
          a.id === id && (a.status === "requested" || a.status === "confirmed")
            ? { ...a, status: "cancelled" }
            : a,
        ),
      );
    },
    async myClinics() {
      await wait(150);
      return [DEMO_CLINIC];
    },
    async clinicAppointments() {
      await wait();
      // The demo clinic receives every request made in this browser, whichever demo doctor was picked.
      return load().map((a) => ({
        id: a.id,
        date: a.date,
        slot: a.slot,
        patientLabel: a.label,
        isNewPatient: true,
        status: a.status,
        reply: a.reply,
        hasCase: a.hasCase,
      }));
    },
    async decide(_p, id, status, reply) {
      await wait();
      save(
        load().map((a) =>
          a.id === id && a.status === "requested"
            ? { ...a, status, reply: reply?.trim() || null }
            : a,
        ),
      );
    },
    async brief(_p, id) {
      await wait(300);
      const a = load().find((x) => x.id === id);
      if (!a || a.status !== "confirmed" || !a.hasCase)
        throw new PatientApiError(404, "NOT_FOUND", "We couldn't find that.");
      return { ...DEMO_BRIEF, visit: { date: a.date, slot: a.slot } };
    },
  };
}

let cached: CareApi | null = null;
let override: CareApi | null = null;
export function setCareApiForTests(api: CareApi | null): void {
  override = api;
}
export function careApi(): CareApi {
  if (override) return override;
  cached ??=
    effectiveApiMode() === "http" ? createHttpCareApi() : createMockCareApi();
  return cached;
}
