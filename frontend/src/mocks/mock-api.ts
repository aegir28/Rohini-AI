import type {
  ChatMessage,
  Person,
  AnalysisRun,
  CaseSummary,
  DocumentItem,
  NewCaseInput,
  Question,
  RunOutcome,
  RunStep,
  SafetyCheckResult,
  ScenarioId,
  SecondOpinionState,
} from "@/domain/types";
import { cleanTitle, distinctTitle, suggestTitle } from "@/lib/case-title";
import { routeIntent, SECTION_CHIPS } from "@/lib/chat/intent";
import { SCHEMA_VERSIONS } from "@/domain/schemas";
import type { AdvisorApi, SafetyCheckInput } from "@/lib/api/types";
import type { PrototypeControls, SampleCase } from "@/lib/prototype-types";
import { buildCrossReview, buildEvidence, buildPerspectives, buildReport, buildTrace } from "./builders";
import { scenarioBlurbs, scenarioList, scenarios, seededCaseIds } from "./scenarios";
import type { ScenarioData } from "./scenarios/types";
import type { CaseReport } from "@/domain/case-report";
import type { CaseFacts, FactState } from "@/domain/case-facts";
import type { ShareLinkFeedback, ShareLinkSummary } from "@/domain/case-share";
import type { NearbyPartner } from "@/domain/partners";
import type { AdminApplication, AdminPartner } from "@/domain/admin-partners";
import type { Appointment, ClinicAppointment, ClinicApplication, OpenDay, ScheduleRow } from "@/domain/appointments";
import { ApiError } from "@/lib/api/http/client";
import { summariseExport, type SupportTicket } from "@/lib/api/http/data-rights";
import type { InboxItem } from "@/domain/clinic";
import sampleCaseReport from "./scenarios/case-report-acc001.json";

/**
 * In-memory, localStorage-backed mock of the Rohini AI backend.
 * Everything here is synthetic. Nothing leaves the browser.
 */

const STORAGE_KEY = "advisorai.mock.v1";
const STEP_MS = 1300;
const TOTAL_STEPS = 14;
const MOCK_PARTNER_CODE = "DEMO2026";
const MOCK_PARTNER_BONUS = 3;
/** The offline demo account belongs to one demo clinic, so its workspace can be tried without a backend. A real
 * account sees a clinic only once an administrator has added it as a member. */
/** A plain local date, `offset` days from today. */
function isoDay(offset: number): string {
  const d = new Date();
  d.setDate(d.getDate() + offset);
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}

/** The next 14 days of the demo clinic: a part of the day is open when its weekday has capacity left (no schedule: all open). */
function mockOpenDays(s: { clinicSchedule: ScheduleRow[]; appointments: { date: string; slot: string; status: string }[] }): OpenDay[] {
  return Array.from({ length: 14 }, (_, i) => {
    const date = isoDay(i);
    const [y, m, d] = date.split("-").map(Number);
    const weekday = (new Date(y!, m! - 1, d).getDay() + 6) % 7;
    const open = (slot: "morning" | "afternoon" | "evening") => {
      if (s.clinicSchedule.length === 0) return true;
      const capacity = s.clinicSchedule.find((r) => r.weekday === weekday && r.slot === slot)?.capacity ?? 0;
      const taken = s.appointments.filter((a) => a.date === date && a.slot === slot && (a.status === "requested" || a.status === "confirmed")).length;
      return capacity > taken;
    };
    return { date, morning: open("morning"), afternoon: open("afternoon"), evening: open("evening") };
  });
}

const MOCK_CLINIC = { id: "clinic-demo", code: "DEMOCLINIC", label: "Demo Clinic", kind: "clinic" as const };

/** Demo tie-ups, Bengaluru-area (the "near you" feature works the same anywhere; these are fixed points so the
 * prototype has something to show without a real partner directory). Featured ones are a paid placement. */
const MOCK_PARTNERS: (Omit<NearbyPartner, "distanceKm"> & { lat: number; lng: number })[] = [
  {
    id: "partner-narayana", code: "NARAYANABGLR", label: "Narayana Health City", kind: "hospital",
    city: "Bengaluru", specialty: "Cardiology", phone: "+91 80 7122 2222", featured: true,
    lat: 12.8151, lng: 77.6479,
  },
  {
    id: "partner-apollo", code: "APOLLOBGLR", label: "Apollo Hospitals Bannerghatta", kind: "hospital",
    city: "Bengaluru", specialty: "Multi-speciality", phone: "+91 80 2630 4050",
    bookingUrl: "https://www.apollohospitals.com/", featured: false,
    lat: 12.8995, lng: 77.5998,
  },
  {
    id: "partner-manipal", code: "MANIPALHSR", label: "Manipal Hospital HSR Layout", kind: "hospital",
    city: "Bengaluru", specialty: "Orthopaedics", phone: "+91 80 2502 4444", featured: false,
    lat: 12.9121, lng: 77.6446,
  },
  {
    id: "partner-redcliffe", code: "REDCLIFFELAB", label: "Redcliffe Labs Koramangala", kind: "lab",
    city: "Bengaluru", specialty: "Diagnostics", phone: "+91 90000 00000", featured: false,
    lat: 12.9352, lng: 77.6245,
  },
];

interface RunRecord {
  id: string;
  caseId: string;
  startedAt: number;
  outcome: RunOutcome;
  /** Set when the user chooses "skip to results". */
  skipped?: boolean;
}

interface Store {
  createdCases: CaseSummary[];
  caseOverrides: Record<string, Partial<CaseSummary>>;
  documents: Record<string, DocumentItem[]>;
  runs: Record<string, RunRecord>;
  questionState: Record<string, Record<string, { status: Question["status"]; note?: string }>>;
  secondOpinion: Record<string, { startedAt: number; documentName: string }>;
  deleted: string[];
  /** Prototype only: how the next analysis of a case should end. */
  pendingOutcome: Record<string, RunOutcome | undefined>;
  /** The family members of the demo account (the owner's own entry is always the first). */
  people: Person[];
  /** The offline demo's chat, per case (the keyword matcher answers; nothing is sent anywhere). */
  chats: Record<string, ChatMessage[]>;
  /** Doctor share links, by case id. */
  shareLinks: Record<string, ShareLinkSummary[]>;
  /** The raw token -> which case's link it opens (the real backend stores only the token's hash; this prototype
   * keeps the mapping in the browser's own storage, which is the only place it ever exists). */
  shareTokens: Record<string, { caseId: string; linkId: string }>;
  /** A doctor's rating, by case id (at most one per link). */
  shareFeedback: Record<string, ShareLinkFeedback[]>;
  /** Confirmed Case File (offline developer mode, off unless setMockConfirmedCaseFile(true)): a doctor's answers, by token. */
  shareFacts?: Record<string, Record<string, { state: FactState; correction?: string; at: string }>>;
  /** Whether this demo account has already redeemed a partner code (once per account, ever). */
  partnerRedeemed: boolean;
  /** How many leads each demo partner has received, by partner id (the mock's stand-in for the real
   * per-partner billing ledger; nothing here is shown to the user). */
  partnerLeads: Record<string, number>;
  /** Cases patients have sent to the demo clinic, newest first. */
  clinicInbox: InboxItem[];
  /** The demo account's own appointment requests, and the demo clinic's view of the same ones. */
  appointments: (Appointment & { patientLabel?: string; isNewPatient: boolean; attendance?: "came" | "no_show" })[];
  /** The demo clinic's opening hours; empty means open every day. */
  clinicSchedule: ScheduleRow[];
  clinicApplication: ClinicApplication | null;
  /** Listings this demo account has reported (the real backend hides one after three different accounts do). */
  partnerReports: Record<string, boolean>;
}

let confirmedCaseFileOn = false;
/** Test hook: the offline developer mode mirrors the backend flag, which is OFF by default. */
export function setMockConfirmedCaseFile(on: boolean): void {
  confirmedCaseFileOn = on;
}
const mockFactsOn = () => confirmedCaseFileOn;
const factsGone = () => new ApiError(404, "NOT_FOUND", "This is not available.", "mock");
/** Synthetic facts for the offline developer mode. */
const MOCK_FACTS: CaseFacts["facts"] = [
  { key: "medicine_0a1b2c3d4e", kind: "medicine", label: "Sample medicine 500 mg tablet" },
  { key: "condition_1a2b3c4d5e", kind: "condition", label: "Sample condition as written in the records" },
  { key: "result_2a3b4c5d6e", kind: "result", label: "Sample result 7.9 % (4-5.6), 12 Mar 2026" },
];

const emptyStore = (): Store => ({
  createdCases: [], caseOverrides: {}, documents: {}, runs: {}, questionState: {}, secondOpinion: {}, deleted: [], pendingOutcome: {}, people: [], chats: {},
  shareLinks: {}, shareTokens: {}, shareFeedback: {}, partnerRedeemed: false, partnerLeads: {},
  partnerReports: {},
  appointments: [],
  clinicSchedule: [],
  clinicApplication: null,
  clinicInbox: [
    { id: "inbox-demo-1", receivedAt: new Date(Date.now() - 20 * 60_000).toISOString(), opened: false, patientLabel: "Asha K, phone ends 1122" },
    { id: "inbox-demo-2", receivedAt: new Date(Date.now() - 3 * 3_600_000).toISOString(), opened: true, lastOpenedAt: new Date(Date.now() - 2 * 3_600_000).toISOString() },
    { id: "inbox-demo-3", receivedAt: new Date(Date.now() - 26 * 3_600_000).toISOString(), opened: true, lastOpenedAt: new Date(Date.now() - 25 * 3_600_000).toISOString() },
  ],
});

/** Great-circle distance in km (haversine) — the same formula the real backend runs in SQL. */
function distanceKm(lat1: number, lng1: number, lat2: number, lng2: number): number {
  const rad = (d: number) => (d * Math.PI) / 180;
  const dLat = rad(lat2 - lat1);
  const dLng = rad(lng2 - lng1);
  const a = Math.sin(dLat / 2) ** 2 + Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(dLng / 2) ** 2;
  return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

let memory: Store | null = null;

function store(): Store {
  if (memory) return memory;
  let loaded: Store | null = null;
  try {
    if (typeof window !== "undefined") {
      const raw = window.localStorage.getItem(STORAGE_KEY);
      if (raw) loaded = { ...emptyStore(), ...(JSON.parse(raw) as Partial<Store>) };
    }
  } catch {
    loaded = null;
  }
  memory = loaded ?? emptyStore();
  return memory;
}

function save() {
  try {
    if (typeof window !== "undefined") window.localStorage.setItem(STORAGE_KEY, JSON.stringify(store()));
  } catch {
    /* storage may be unavailable (private mode); the prototype still works in memory */
  }
}

const MOCK_MAX_OTHERS = 4;
const MOCK_CHAT_LIMIT = 20;
function mockPeople(): Person[] {
  const s = store();
  if (!s.people.some((p) => p.isSelf)) {
    s.people.unshift({ id: "p_self", displayName: "Me", relation: "self", isSelf: true, createdAt: new Date().toISOString(), ageYears: 52, sex: "M" });
  }
  return s.people;
}

const delay = (ms = 220) => new Promise<void>((resolve) => setTimeout(resolve, ms));

// ── Lookup helpers ───────────────────────────────────────

function seedCases(): CaseSummary[] {
  return (Object.values(seededCaseIds) as ScenarioId[]).map((id) => scenarios[id].seedCase);
}

function allCases(): CaseSummary[] {
  const s = store();
  return [...s.createdCases, ...seedCases()]
    .filter((c) => !s.deleted.includes(c.id))
    .map((c) => ({ ...c, ...(s.caseOverrides[c.id] ?? {}) }))
    .sort((a, b) => b.updatedAt.localeCompare(a.updatedAt));
}

function findCase(caseId: string): CaseSummary | null {
  return allCases().find((c) => c.id === caseId) ?? null;
}

function scenarioFor(c: CaseSummary): ScenarioData {
  return scenarios[c.scenario ?? "cardiology"];
}

function patchCase(caseId: string, patch: Partial<CaseSummary>) {
  const s = store();
  const created = s.createdCases.find((c) => c.id === caseId);
  if (created) Object.assign(created, patch);
  else s.caseOverrides[caseId] = { ...(s.caseOverrides[caseId] ?? {}), ...patch };
  save();
}

function hasResults(c: CaseSummary): boolean {
  return c.status === "complete" || c.status === "partial";
}

// ── Runs ─────────────────────────────────────────────────

function seededRun(c: CaseSummary): AnalysisRun {
  const sc = scenarioFor(c);
  const steps: RunStep[] = Array.from({ length: TOTAL_STEPS }, (_, i) => ({
    n: i + 1,
    status: sc.stepNotes[i + 1] ? "warning" : "done",
    note: sc.stepNotes[i + 1],
  }));
  return {
    schema_version: SCHEMA_VERSIONS.run,
    id: c.runId ?? "r_seed", caseId: c.id, status: sc.finalStatus, progress: 1, steps,
    startedAt: new Date(Date.parse(c.updatedAt) - 4 * 60_000).toISOString(), finishedAt: c.updatedAt, warnings: sc.runWarnings,
  };
}

function computeRun(rec: RunRecord): AnalysisRun {
  const c = findCase(rec.caseId);
  const sc = c ? scenarioFor(c) : scenarios.cardiology;
  const elapsed = rec.skipped ? Number.MAX_SAFE_INTEGER : Date.now() - rec.startedAt;
  const current = Math.floor(elapsed / STEP_MS); // index of the step now running (0-based)
  const failAt = 4;
  const partialNotes: Record<number, string> = Object.keys(sc.stepNotes).length
    ? (sc.stepNotes as Record<number, string>)
    : { 2: "One file couldn't be read clearly.", 7: "One perspective didn't finish; continuing without it." };

  const steps: RunStep[] = Array.from({ length: TOTAL_STEPS }, (_, i): RunStep => {
    const n = i + 1;
    if (rec.outcome === "failed" && n === failAt && current >= i) {
      return { n, status: "failed", note: "A document was too blurry to read safely." };
    }
    if (rec.outcome === "failed" && current >= failAt - 1 && n > failAt) {
      return { n, status: "skipped", note: "Not started, because an earlier step couldn't finish." };
    }
    if (i < current) {
      if (rec.outcome === "partial" && partialNotes[n]) return { n, status: "warning", note: partialNotes[n] };
      return { n, status: "done" };
    }
    if (i === current) return { n, status: "running" };
    return { n, status: "pending" };
  });

  const failed = rec.outcome === "failed" && current >= failAt - 1;
  const finished = failed || current >= TOTAL_STEPS;
  const status: AnalysisRun["status"] = !finished ? "running" : failed ? "failed" : rec.outcome === "partial" ? "partial" : "complete";
  const progress = failed ? (failAt - 1) / TOTAL_STEPS : Math.min(1, current / TOTAL_STEPS);

  return {
    schema_version: SCHEMA_VERSIONS.run,
    id: rec.id, caseId: rec.caseId, status, progress, steps,
    startedAt: new Date(rec.startedAt).toISOString(),
    finishedAt: finished ? new Date().toISOString() : undefined,
    failure: failed
      ? { title: "We couldn't finish reading your records", body: "One document looked too blurry to read safely, so we stopped rather than guess. Please add a clearer copy and try again. Nothing was shared or lost." }
      : undefined,
    warnings: finished && rec.outcome === "partial" ? (sc.runWarnings.length ? sc.runWarnings : ["Some documents or perspectives could not be completed. The report says so wherever it matters."]) : [],
  };
}

/** When a run finishes, move the case to its final state exactly once. */
function settle(run: AnalysisRun) {
  if (run.status === "running") return;
  const c = findCase(run.caseId);
  // Only the case's current run may settle it (a stale run must not overwrite a retry).
  if (!c || c.status !== "processing" || c.runId !== run.id) return;
  patchCase(c.id, { status: run.status, updatedAt: new Date().toISOString() });
}

// ── Safety gate ──────────────────────────────────────────

const RED_FLAGS: { re: RegExp; category: NonNullable<SafetyCheckResult["category"]> }[] = [
  { re: /chest pain (right )?now|pain in (my )?chest (right )?now|crushing chest/i, category: "cardiac" },
  { re: /stroke|face (is )?drooping|slurred speech|sudden weakness/i, category: "stroke" },
  { re: /can'?t breathe|cannot breathe|breathless at rest|short of breath at rest|struggling to breathe/i, category: "breathing" },
  { re: /heavy bleeding|bleeding (heavily|a lot)|won'?t stop bleeding/i, category: "bleeding" },
  { re: /suicid|kill myself|end my life|want to die|harm myself/i, category: "self_harm" },
];

const SYMPTOM_CATEGORY: Record<string, NonNullable<SafetyCheckResult["category"]>> = {
  chest_pain_now: "cardiac", stroke_signs: "stroke", breathless_rest: "breathing", heavy_bleeding: "bleeding", self_harm: "self_harm",
};

function runSafetyCheck(input: SafetyCheckInput): SafetyCheckResult {
  const matched: string[] = [];
  let category: SafetyCheckResult["category"];
  for (const sym of input.currentSymptoms) {
    matched.push(sym);
    category ??= SYMPTOM_CATEGORY[sym];
  }
  for (const rule of RED_FLAGS) {
    const hit = input.text.match(rule.re);
    if (hit) {
      matched.push(hit[0]);
      category ??= rule.category;
    }
  }
  return { redFlag: matched.length > 0, matched, category };
}

// ── API ─────────────────────────────────────────────────

function requireResults(caseId: string): { c: CaseSummary; sc: ScenarioData } | null {
  const c = findCase(caseId);
  if (!c || !hasResults(c)) return null;
  return { c, sc: scenarioFor(c) };
}

function mergedQuestions(c: CaseSummary, sc: ScenarioData): Question[] {
  const overrides = store().questionState[c.id] ?? {};
  return sc.questions.map((q) => ({ ...q, ...(overrides[q.id] ?? {}) }));
}

function secondOpinionState(c: CaseSummary): SecondOpinionState {
  const so = store().secondOpinion[c.id];
  if (!so) return { status: "none" };
  const ready = Date.now() - so.startedAt > 3200;
  return { status: ready ? "ready" : "processing", documentName: so.documentName };
}

const mockTickets: SupportTicket[] = [];

export const mockApi: AdvisorApi = {
  async listCases() {
    await delay();
    return allCases();
  },

  async getCase(caseId) {
    await delay(120);
    return findCase(caseId);
  },

  async getCaseOverview(caseId) {
    await delay(160);
    const c = findCase(caseId);
    if (!c) return null;
    const sc = scenarioFor(c);
    const documents = store().documents[caseId] ?? (seededCaseIds[caseId] ? sc.documents : []);
    return { summary: c, documents, highlights: hasResults(c) ? sc.highlights : [], analysisAvailable: hasResults(c) };
  },

  async getCaseChat(caseId) {
    await delay();
    const messages = store().chats[caseId] ?? [];
    return { messages, remaining: Math.max(0, MOCK_CHAT_LIMIT - messages.filter((m) => m.role === "user").length), limit: MOCK_CHAT_LIMIT };
  },

  async askAboutCase(caseId, message, language) {
    await delay(300);
    const s = store();
    const thread = (s.chats[caseId] ??= []);
    const asked = thread.filter((m) => m.role === "user").length;
    const lang = language ?? "en";
    const now = new Date().toISOString();
    const q: ChatMessage = { id: `q_${Math.random().toString(16).slice(2, 8)}`, role: "user", kind: "question", text: message, createdAt: now, language: lang, sources: [] };
    // The offline demo has no model: the keyword matcher points to the part of the report that is asked about.
    const section = routeIntent(message);
    const reply: ChatMessage =
      asked >= MOCK_CHAT_LIMIT
        ? { id: `a_${Math.random().toString(16).slice(2, 8)}`, role: "assistant", kind: "limit", text: "You have used all the questions for this case.", createdAt: now, language: lang, sources: [] }
        : section
          ? { id: `a_${Math.random().toString(16).slice(2, 8)}`, role: "assistant", kind: "answer", text: `You can find this under “${SECTION_CHIPS.find((c) => c.section === section)?.label ?? "your report"}” in your report.`, createdAt: now, language: lang, section: "in_short", sources: [] }
          : { id: `a_${Math.random().toString(16).slice(2, 8)}`, role: "assistant", kind: "not_in_case", text: "This is not in your report. Please ask your doctor.", createdAt: now, language: lang, sources: [] };
    thread.push(q, reply);
    save();
    return { messages: [q, reply], remaining: Math.max(0, MOCK_CHAT_LIMIT - thread.filter((m) => m.role === "user").length), limit: MOCK_CHAT_LIMIT };
  },

  // Offline developer mode has no payments: one credit, and buying is switched off.
  async getCredits() {
    await delay();
    return {
      balance: 1,
      canBuy: true,
      packs: [
        { id: "pack_1", credits: 1, label: "Single", prices: { INR: 9900, USD: 119 } },
        { id: "pack_3", credits: 3, label: "Family", prices: { INR: 49900, USD: 599 } },
        { id: "pack_10", credits: 10, label: "Care", prices: { INR: 139900, USD: 1699 } },
      ],
      recent: [],
    };
  },

  async createCreditOrder() {
    throw new Error("PAYMENTS_UNAVAILABLE");
  },

  async confirmCreditPayment() {
    throw new Error("PAYMENTS_UNAVAILABLE");
  },

  async confirmPlayPurchase() {
    throw new Error("PAYMENTS_UNAVAILABLE");
  },

  async listPeople() {
    await delay();
    const people = mockPeople();
    return { people, maxOthers: MOCK_MAX_OTHERS, slotsLeft: Math.max(0, MOCK_MAX_OTHERS - people.filter((p) => !p.isSelf).length) };
  },

  async addPerson(input) {
    await delay();
    const people = mockPeople();
    if (people.filter((p) => !p.isSelf).length >= MOCK_MAX_OTHERS) throw new Error("PERSON_LIMIT_REACHED");
    const added: Person = {
      id: `p_${Math.random().toString(16).slice(2, 7)}`, displayName: input.displayName.trim(), relation: input.relation, isSelf: false,
      createdAt: new Date().toISOString(), sex: input.sex, dateOfBirth: input.dateOfBirth, ageYears: input.ageYears, ageMonths: input.ageMonths,
      pregnancyStatus: input.pregnancyStatus, consentBasis: (input.ageYears ?? 99) < 18 ? "guardian" : "permission", consentedAt: new Date().toISOString(),
    };
    people.push(added);
    save();
    return added;
  },

  async updatePerson(personId, patch) {
    await delay();
    const found = mockPeople().find((p) => p.id === personId);
    if (!found) throw new Error("PERSON_NOT_FOUND");
    Object.assign(found, patch);
    save();
    return found;
  },

  async removePerson(personId) {
    await delay();
    const s = store();
    const found = mockPeople().find((p) => p.id === personId);
    if (!found || found.isSelf) throw new Error("PERSON_NOT_FOUND");
    s.people = s.people.filter((p) => p.id !== personId);
    save();
  },

  async getHealthBook(personId) {
    await delay();
    const found = mockPeople().find((p) => p.id === personId);
    if (!found) throw new Error("PERSON_NOT_FOUND");
    if (!found.isSelf) return { reportsUsed: 0, trends: [], history: [], medicines: [], pendingTests: [], toAsk: [], toCollect: [] };
    // Fictional values, for the clickable prototype only.
    return {
      reportsUsed: 2,
      since: "2026-01-12",
      trends: [
        {
          name: "Haemoglobin",
          unit: "g/dL",
          range: { low: 12, high: 15 },
          points: [
            { date: "2026-01-10", value: 9.1, status: "low" as const, caseId: "mock-case-1" },
            { date: "2026-05-12", value: 10.4, status: "low" as const, caseId: "mock-case-2" },
          ],
          change: { absolute: 1.3, percent: 14.3 },
          versusPrintedRange: "closer" as const,
          summary:
            "Haemoglobin went up from 9.1 to 10.4 g/dL between 10 Jan 2026 and 12 May 2026. It is still outside the laboratory's printed range, but closer to it than before. A doctor can say what this change means.",
        },
      ],
      history: [
        { date: "2026-05-12", label: "Blood test", kind: "test" as const, caseId: "mock-case-2" },
        { date: "2026-01-10", label: "Blood test", kind: "test" as const, caseId: "mock-case-1" },
        { date: "2025-12-01", label: "Chest X-ray", kind: "imaging" as const, caseId: "mock-case-1" },
      ],
      medicines: [{ name: "Iron tablet 100 mg", caseId: "mock-case-2", seenOn: "2026-05-14", frequency: "once daily" }],
      pendingTests: [{ text: "Vitamin B12 test", caseId: "mock-case-2" }],
      toAsk: [{ caseId: "mock-case-2", title: "Tiredness", open: 3, total: 5 }],
      toCollect: [{ text: "The written report of the chest X-ray", kind: "report" as const, caseId: "mock-case-1" }],
    };
  },

  async createCase(input: NewCaseInput) {
    await delay(300);
    const person = input.personId ? mockPeople().find((p) => p.id === input.personId) : mockPeople().find((p) => p.isSelf);
    if (input.personId && !person) throw new Error("PERSON_NOT_FOUND");
    if (person && input.personId) {
      input = { ...input, ageYears: person.ageYears ?? input.ageYears, sex: person.sex ?? input.sex };
    }
    const id = `c_${Math.random().toString(16).slice(2, 5)}`;
    const code = `AC-${id.slice(2).toUpperCase()}`;
    const c: CaseSummary = {
      id, code, ownerLabel: "You (synthetic demo)", title: distinctTitle(suggestTitle(input.concern, input.intent), allCases().map((x) => x.title ?? ""), new Date(), code), ageYears: input.ageYears, sex: input.sex, concern: input.concern,
      proposedTreatment: input.proposedTreatment || undefined, reportLanguage: input.reportLanguage ?? "en", status: "awaiting_upload", scenario: input.scenario ?? "cardiology",
      documentCount: 0, updatedAt: new Date().toISOString(), specialtyLabel: "New case",
      personId: person?.id, personName: person?.displayName, personRelation: person?.relation,
    };
    store().createdCases.unshift(c);
    store().documents[id] = [];
    save();
    return c;
  },

  async setReportLanguage(caseId, language) {
    await delay();
    const found = allCases().find((x) => x.id === caseId);
    if (!found) throw new Error("CASE_NOT_FOUND");
    patchCase(caseId, { reportLanguage: language });
    return { ...found, reportLanguage: language };
  },

  async getDocumentViewUrl() {
    return null; // the demo has no stored pictures
  },

  async getEvidenceReview(caseId) {
    // The demo holds no photographed prescription, so there is nothing to review (a real, explicit state).
    return { schemaVersion: "prescription-evidence.v1", caseId, state: "not_present", documents: [] };
  },

  async reviewEvidenceItem() {
    throw new Error("EVIDENCE_NOT_FOUND"); // unreachable in the demo: it never shows an item to review
  },

  async renameCase(caseId, title) {
    await delay();
    const found = allCases().find((x) => x.id === caseId);
    if (!found) throw new Error("CASE_NOT_FOUND");
    const wanted = cleanTitle(title);
    if (!wanted) throw new Error("A case name cannot be empty.");
    const named = distinctTitle(wanted, allCases().filter((x) => x.id !== caseId).map((x) => x.title ?? ""), new Date(), found.code);
    patchCase(caseId, { title: named });
    return { ...found, title: named };
  },

  async deleteAccount() {
    await delay();
    return {
      deletedAt: new Date().toISOString(),
      removed: { people: 1, cases: allCases().length, documents: 0, reports: 0, chat_messages: 0, share_links: 0, appointments: 0, notice_devices: 0, tickets: mockTickets.length, credit_orders: 0 },
      filesRemoved: 0,
      alsoRemoved: ["profile", "sign-in account", "credit balance history", "notices on this phone"],
      retained: [
        { item: "paid_orders", reason: "A money record of paid credit purchases without your name." },
        { item: "audit_log", reason: "Earlier activity entries with codes only." },
        { item: "backups", reason: "Database backups age out on the provider's schedule." },
      ],
    };
  },

  async exportMyData() {
    await delay();
    const text = JSON.stringify({ format: "rohini-ai-export-v1", note: "sample data", cases: allCases().map((c) => ({ id: c.id, title: c.title })), support_tickets: mockTickets }, null, 2);
    return summariseExport(text);
  },

  async withdrawAllConsents() {
    await delay();
    return { shareLinksRevoked: 0, noticeDevicesRemoved: 0, remindersStopped: 0, appConsentCleared: true };
  },

  async createSupportTicket(input) {
    await delay();
    const now = new Date().toISOString();
    const id = `tk_${mockTickets.length + 1}`;
    mockTickets.unshift({ id, kind: input.kind, caseId: input.caseId ?? null, message: input.message, status: "open", resolution: null, createdAt: now, updatedAt: now });
    return id;
  },

  async listMySupportTickets() {
    await delay();
    return [...mockTickets];
  },

  async listAdminSupportTickets() {
    await delay();
    return mockTickets.map((tk) => ({ ...tk, ownerUserId: "sample-owner" }));
  },

  async updateAdminSupportTicket(id, input) {
    await delay();
    const found = mockTickets.find((tk) => tk.id === id);
    if (found) Object.assign(found, { status: input.status, resolution: input.resolution ?? found.resolution, updatedAt: new Date().toISOString() });
  },

  async registerPushDevice() {
    await delay();
  },

  async unregisterPushDevice() {
    await delay();
  },

  async deleteCase(caseId) {
    await delay();
    const s = store();
    s.createdCases = s.createdCases.filter((c) => c.id !== caseId);
    if (!s.deleted.includes(caseId)) s.deleted.push(caseId);
    delete s.documents[caseId];
    save();
  },

  async safetyCheck(input) {
    await delay(350);
    return runSafetyCheck(input);
  },

  async getDocuments(caseId) {
    await delay(150);
    const c = findCase(caseId);
    if (!c) return [];
    return store().documents[caseId] ?? (seededCaseIds[caseId] ? scenarioFor(c).documents : []);
  },

  async uploadDocument(caseId, file) {
    await delay(700);
    const lower = file.name.toLowerCase();
    const doc: DocumentItem = {
      id: `d_up_${Math.random().toString(16).slice(2, 7)}`, name: file.name,
      type: /lab|blood|hba1c/.test(lower) ? "lab" : /ecg/.test(lower) ? "ecg" : /rx|prescription|medic/.test(lower) ? "prescription" : /mri|xray|x-ray|scan|angio/.test(lower) ? "imaging" : "other",
      pages: 1, sizeKb: file.sizeKb, status: "ready", uploadedAt: new Date().toISOString(),
      note: "Prototype: files are not read. Results come from the sample case you choose.",
    };
    const s = store();
    s.documents[caseId] = [...(s.documents[caseId] ?? []), doc];
    patchCase(caseId, { documentCount: s.documents[caseId].length });
    return doc;
  },

  async removeDocument(caseId, docId) {
    await delay(200);
    const s = store();
    s.documents[caseId] = (s.documents[caseId] ?? []).filter((d) => d.id !== docId);
    patchCase(caseId, { documentCount: s.documents[caseId].length });
  },

  async startAnalysis(caseId) {
    await delay(300);
    const c = findCase(caseId);
    if (!c) throw new Error("Case not found");
    const sc = scenarioFor(c);
    const runId = `r_${Math.random().toString(16).slice(2, 6)}`;
    store().runs[runId] = { id: runId, caseId, startedAt: Date.now(), outcome: store().pendingOutcome[caseId] ?? sc.finalStatus };
    delete store().pendingOutcome[caseId];
    patchCase(caseId, { status: "processing", runId, updatedAt: new Date().toISOString() });
    return { runId };
  },

  async startReanalysis(caseId, input) {
    await delay(300);
    const c = findCase(caseId);
    if (!c) throw new Error("Case not found");
    const sc = scenarioFor(c);
    const runId = `r_${Math.random().toString(16).slice(2, 6)}`;
    store().runs[runId] = { id: runId, caseId, startedAt: Date.now(), outcome: sc.finalStatus };
    patchCase(caseId, { status: "processing", runId, updatedAt: new Date().toISOString() });
    return { runId, mode: input.mode === "full" ? ("full" as const) : ("quick" as const) };
  },

  async listReportVersions(caseId) {
    await delay(120);
    const c = findCase(caseId);
    if (!c?.runId) return [];
    return [{ version: 1, runId: c.runId, mode: "first" as const }];
  },

  async getWhatChanged() {
    await delay(120);
    return null;
  },

  async getAdminStatus() {
    return false;
  },

  async reportAdminError() {
    throw new Error("Not available in the demo.");
  },

  async getAdminErrorStats() {
    return { auto_corrected: [], reported: [], mistake_codes: [] };
  },

  async listAdminErrorReports() {
    return [];
  },

  async adminReanalyze() {
    return {};
  },

  async getAdminAccuracy() {
    return { runs: [], ratings: [] };
  },

  async listAdminRegistries() {
    return { medicines: [], lab_ranges: [], red_flags: [], case_types: [], specialist_packs: [], must_not_miss: [] };
  },

  async reviewAdminRegistryItem() {
    throw new Error("Not available in the demo.");
  },

  async getAdminSampleQueue() {
    return [];
  },

  async rateAdminSample() {
    throw new Error("Not available in the demo.");
  },

  async listAdminSampleRatings() {
    return [];
  },

  async markAdminSampleRating() {
    throw new Error("Not available in the demo.");
  },

  async logReportDownload() {
    await delay(60);
  },

  async getAdminFullAnalysis(runId) {
    return { run_id: runId, artifacts: [] };
  },

  async resumeAnalysis(runId) {
    await delay(200);
    const rec = store().runs[runId];
    if (rec) {
      rec.startedAt = Date.now();
      rec.outcome = "complete";
    }
  },

  async getRun(runId) {
    await delay(120);
    const rec = store().runs[runId];
    if (rec) {
      const run = computeRun(rec);
      settle(run);
      return run;
    }
    const seeded = allCases().find((c) => c.runId === runId);
    return seeded ? seededRun(seeded) : null;
  },

  async getTimeline(caseId) {
    await delay();
    const r = requireResults(caseId);
    return r ? r.sc.timeline : null;
  },

  async getPerspectives(caseId) {
    await delay();
    const r = requireResults(caseId);
    return r ? buildPerspectives(r.sc, r.c.id, r.c.runId ?? "r_demo") : null;
  },

  async getEvidence(caseId) {
    await delay();
    const r = requireResults(caseId);
    return r ? buildEvidence(r.sc) : null;
  },

  async getCrossReview(caseId) {
    await delay();
    const r = requireResults(caseId);
    return r ? buildCrossReview(r.sc) : null;
  },

  async getSynthesis(caseId) {
    await delay();
    const r = requireResults(caseId);
    return r ? r.sc.synthesis : null;
  },


  async getReport(caseId) {
    await delay(280);
    const r = requireResults(caseId);
    if (!r) return null;
    return buildReport(r.sc, r.c.id, r.c.runId ?? "r_demo", r.c.updatedAt);
  },

  async getCaseReport(caseId) {
    await delay(200);
    const r = requireResults(caseId);
    if (!r) return null;
    // The same synthetic fixture for every demo case: a case report built by the backend engine, then frozen.
    return { ...(sampleCaseReport as unknown as CaseReport), case_id: r.c.id };
  },

  async getRunCaseReport(runId) {
    await delay(200);
    // The demo shows the same synthetic dashboard a few seconds in, so the progressive screen can be seen.
    const rec = store().runs[runId];
    if (!rec || Date.now() - rec.startedAt < 4000) return null;
    return { ...(sampleCaseReport as unknown as CaseReport), case_id: rec.caseId };
  },

  async getQuestions(caseId) {
    await delay();
    const r = requireResults(caseId);
    return r ? mergedQuestions(r.c, r.sc) : null;
  },

  async updateQuestion(caseId, questionId, patch) {
    await delay(80);
    const r = requireResults(caseId);
    if (!r) throw new Error("No questions for this case yet");
    const s = store();
    const prev = s.questionState[caseId]?.[questionId];
    const base = r.sc.questions.find((q) => q.id === questionId);
    if (!base) throw new Error("Question not found");
    s.questionState[caseId] = {
      ...(s.questionState[caseId] ?? {}),
      [questionId]: { status: patch.status ?? prev?.status ?? base.status, note: patch.note ?? prev?.note },
    };
    save();
    return mergedQuestions(r.c, r.sc).find((q) => q.id === questionId)!;
  },

  async getTrace(caseId, itemId) {
    await delay(180);
    const c = findCase(caseId);
    if (!c) return null;
    return buildTrace(scenarioFor(c), itemId);
  },

  async getSecondOpinion(caseId) {
    await delay(120);
    const c = findCase(caseId);
    return c ? secondOpinionState(c) : { status: "none" };
  },

  async submitSecondOpinion(caseId, file) {
    await delay(500);
    store().secondOpinion[caseId] = { startedAt: Date.now(), documentName: file.name };
    save();
    return { status: "processing", documentName: file.name };
  },

  async getComparison(caseId) {
    await delay(200);
    const r = requireResults(caseId);
    if (!r) return null;
    return secondOpinionState(r.c).status === "ready" ? r.sc.comparison : null;
  },

  async createShareLink(caseId, input) {
    await delay(300);
    if (!requireResults(caseId)) throw new Error("SHARE_LINK_NOT_READY");
    const id = `share-${crypto.randomUUID()}`;
    const token = crypto.randomUUID().replace(/-/g, "");
    const now = new Date();
    const expiresAt = new Date(now.getTime() + (input.hours ?? 336) * 3_600_000).toISOString();
    const s = store();
    const link: ShareLinkSummary = {
      id, caseId, runId: input.runId, note: input.note, createdAt: now.toISOString(), expiresAt,
      maxViews: input.maxViews, viewCount: 0, status: "active",
    };
    s.shareLinks[caseId] = [link, ...(s.shareLinks[caseId] ?? [])];
    s.shareTokens[token] = { caseId, linkId: id };
    save();
    return { id, token, expiresAt };
  },

  async listShareLinks(caseId) {
    await delay(150);
    return store().shareLinks[caseId] ?? [];
  },

  async revokeShareLink(caseId, linkId) {
    await delay(150);
    const s = store();
    s.shareLinks[caseId] = (s.shareLinks[caseId] ?? []).map((l) => (l.id === linkId ? { ...l, status: "revoked" as const, revokedAt: new Date().toISOString() } : l));
    save();
  },

  async listShareFeedback(caseId) {
    await delay(150);
    return store().shareFeedback[caseId] ?? [];
  },

  async openSharedCase(token) {
    await delay(300);
    const found = store().shareTokens[token];
    const notFound = () => new Error("NOT_FOUND");
    if (!found) throw notFound();
    const link = (store().shareLinks[found.caseId] ?? []).find((l) => l.id === found.linkId);
    if (!link || link.status === "revoked" || new Date(link.expiresAt).getTime() <= Date.now() || (link.maxViews !== undefined && link.viewCount >= link.maxViews)) {
      throw notFound();
    }
    link.viewCount += 1;
    save();
    return { caseReport: { ...(sampleCaseReport as unknown as CaseReport), case_id: found.caseId } };
  },

  // Confirmed Case File v0: OFF unless setMockConfirmedCaseFile(true), like the backend flag.
  async listSharedCaseFacts(token) {
    await delay(150);
    const found = mockFactsOn() ? store().shareTokens[token] : undefined;
    if (!found) throw factsGone();
    const answers = store().shareFacts?.[token] ?? {};
    const facts: CaseFacts["facts"] = MOCK_FACTS.map((f) => ({ ...f, ...(answers[f.key] ? { state: answers[f.key].state, correction: answers[f.key].correction } : {}) }));
    return { facts, overall: Object.keys(answers).length === MOCK_FACTS.length };
  },

  async answerSharedCaseFact(token, key, input) {
    await delay(150);
    if (!mockFactsOn() || !store().shareTokens[token] || !MOCK_FACTS.some((f) => f.key === key)) throw factsGone();
    if ((input.state === "corrected") !== Boolean(input.correction?.trim())) throw new ApiError(400, "BAD_REQUEST", "A correction is needed when a fact is marked corrected, and only then.", "mock");
    const s = store();
    s.shareFacts = { ...(s.shareFacts ?? {}), [token]: { ...(s.shareFacts?.[token] ?? {}), [key]: { state: input.state, correction: input.correction?.trim() || undefined, at: new Date().toISOString() } } };
    save();
  },

  async confirmSharedCaseOverall(token) {
    await delay(150);
    if (!mockFactsOn() || !store().shareTokens[token]) throw factsGone();
    const s = store();
    const now = new Date().toISOString();
    const mine = { ...(s.shareFacts?.[token] ?? {}) };
    for (const f of MOCK_FACTS) mine[f.key] ??= { state: "confirmed", at: now };
    s.shareFacts = { ...(s.shareFacts ?? {}), [token]: mine };
    save();
  },

  async getCaseFactReview(caseId) {
    await delay(150);
    const s = store();
    const token = Object.keys(s.shareFacts ?? {}).find((t) => s.shareTokens[t]?.caseId === caseId);
    if (!mockFactsOn() || !token) throw factsGone();
    const answers = Object.entries(s.shareFacts?.[token] ?? {});
    const count = (st: FactState) => answers.filter(([, a]) => a.state === st).length;
    return {
      reviewedAt: answers.map(([, a]) => a.at).sort().at(-1) ?? new Date().toISOString(),
      confirmed: count("confirmed"),
      corrected: count("corrected"),
      notSure: count("not_sure"),
      correctedFacts: answers.flatMap(([key, a]) => {
        const f = MOCK_FACTS.find((x) => x.key === key);
        return f && a.state === "corrected" && a.correction ? [{ key, kind: f.kind, label: f.label, correction: a.correction }] : [];
      }),
    };
  },

  async submitSharedCaseFeedback(token, input) {
    await delay(200);
    const found = store().shareTokens[token];
    if (!found) throw new Error("NOT_FOUND");
    const s = store();
    const entry: ShareLinkFeedback = { linkId: found.linkId, caseId: found.caseId, rating: input.rating, note: input.note, createdAt: new Date().toISOString() };
    s.shareFeedback[found.caseId] = [entry, ...(s.shareFeedback[found.caseId] ?? []).filter((f) => f.linkId !== found.linkId)];
    save();
  },

  // Offline developer mode has one standing demo code; a real account may redeem only one code, ever.
  async checkPartnerCode(code) {
    await delay(150);
    if (store().partnerRedeemed) return {};
    if (code.trim().toUpperCase() !== MOCK_PARTNER_CODE) return {};
    return { offer: { label: "Rohini AI demo partner", bonusCredits: MOCK_PARTNER_BONUS } };
  },

  async redeemPartnerCode(code) {
    await delay(250);
    const s = store();
    if (s.partnerRedeemed) throw new Error("PARTNER_CODE_ALREADY_USED");
    if (code.trim().toUpperCase() !== MOCK_PARTNER_CODE) throw new Error("PARTNER_CODE_INVALID");
    s.partnerRedeemed = true;
    save();
    return { label: "Rohini AI demo partner", bonusCredits: MOCK_PARTNER_BONUS, balance: 1 + MOCK_PARTNER_BONUS };
  },

  async getNearbyPartners(lat, lng, radiusKm = 25) {
    await delay(300);
    return MOCK_PARTNERS.map(({ lat: plat, lng: plng, ...p }): NearbyPartner => ({ ...p, distanceKm: distanceKm(lat, lng, plat, plng) }))
      .filter((p) => p.distanceKm <= radiusKm)
      .sort((a, b) => Number(b.featured) - Number(a.featured) || a.distanceKm - b.distanceKm);
  },

  async recordPartnerLead(partnerId) {
    await delay(100);
    const s = store();
    s.partnerLeads[partnerId] = (s.partnerLeads[partnerId] ?? 0) + 1;
    save();
  },

  async reportPartner(partnerId) {
    await delay(150);
    const s = store();
    s.partnerReports[partnerId] = true;
    save();
  },

  async getMyClinics() {
    await delay(150);
    return [
      {
        ...MOCK_CLINIC,
        subscriptionTier: "clinic" as const,
        subscriptionStatus: "trial" as const,
        trialEndsAt: new Date(Date.now() + 23 * 86_400_000).toISOString(),
        trialDaysLeft: 23,
        accepting: true,
      },
    ];
  },

  async lookupClinic(code) {
    await delay(150);
    if (code.trim().toUpperCase() !== MOCK_CLINIC.code) throw new Error("NOT_FOUND");
    return { label: MOCK_CLINIC.label, kind: MOCK_CLINIC.kind };
  },

  async sendCaseToClinic(code, _caseId, runId, label) {
    await delay(250);
    if (code.trim().toUpperCase() !== MOCK_CLINIC.code) throw new Error("NOT_FOUND");
    const s = store();
    const id = `inbox-${runId}`;
    if (!s.clinicInbox.some((i) => i.id === id)) s.clinicInbox.unshift({ id, receivedAt: new Date().toISOString(), opened: false, ...(label?.trim() ? { patientLabel: label.trim() } : {}) });
    save();
  },

  async getClinicBilling(partnerId) {
    await delay(150);
    if (partnerId !== MOCK_CLINIC.id) throw new Error("NOT_FOUND");
    return { subscriptionStatus: "trial" as const, trialEndsAt: new Date(Date.now() + 23 * 86_400_000).toISOString(), graceDays: 7, invoices: [] };
  },

  async confirmClinicPlaySubscription(partnerId) {
    await delay(150);
    if (partnerId !== MOCK_CLINIC.id) throw new Error("NOT_FOUND");
    return "active" as const;
  },

  async getClinicStats(partnerId) {
    await delay(150);
    if (partnerId !== MOCK_CLINIC.id) throw new Error("NOT_FOUND");
    const inbox = store().clinicInbox;
    const opened = inbox.filter((i) => i.opened).length;
    return {
      received: inbox.length,
      opened,
      estimatedMinutesSaved: opened * 2,
      nearbyViewed: 0,
      nearbyCalled: 0,
      nearbyDirections: 0,
      nearbyBooked: 0,
    };
  },

  async getClinicInbox(partnerId) {
    await delay(150);
    if (partnerId !== MOCK_CLINIC.id) throw new Error("NOT_FOUND");
    return store().clinicInbox;
  },

  async requestAppointment(input) {
    await delay(250);
    if (input.code.trim().toUpperCase() !== MOCK_CLINIC.code) throw new Error("NOT_FOUND");
    const s = store();
    const open = mockOpenDays(s).find((d) => d.date === input.date);
    if (!open || !open[input.slot]) throw new ApiError(409, "CONFLICT", "That time was just taken. Pick another.", "mock");
    const id = `appt-${Date.now()}`;
    s.appointments.unshift({
      id,
      clinicLabel: MOCK_CLINIC.label,
      date: input.date,
      slot: input.slot,
      status: "requested",
      createdAt: new Date().toISOString(),
      isNewPatient: !s.appointments.some((a) => a.status !== "cancelled"),
      ...(input.label?.trim() ? { patientLabel: input.label.trim() } : {}),
    });
    save();
    return id;
  },

  async getMyAppointments() {
    await delay(150);
    return store().appointments.map((a) => ({ id: a.id, clinicLabel: a.clinicLabel, date: a.date, slot: a.slot, status: a.status, createdAt: a.createdAt, ...(a.reply ? { reply: a.reply } : {}) }));
  },

  async cancelAppointment(id) {
    await delay(150);
    const a = store().appointments.find((x) => x.id === id && (x.status === "requested" || x.status === "confirmed"));
    if (!a) throw new Error("NOT_FOUND");
    a.status = "cancelled";
    save();
  },

  async getClinicAppointments(partnerId) {
    await delay(150);
    if (partnerId !== MOCK_CLINIC.id) throw new Error("NOT_FOUND");
    const rows: ClinicAppointment[] = store().appointments.map((a) => ({
      id: a.id, date: a.date, slot: a.slot, status: a.status, createdAt: a.createdAt, isNewPatient: a.isNewPatient,
      ...(a.patientLabel ? { patientLabel: a.patientLabel } : {}), ...(a.reply ? { reply: a.reply } : {}),
      ...(a.attendance ? { attendance: a.attendance } : {}),
    }));
    return rows.sort((a, b) => Number(b.status === "requested") - Number(a.status === "requested"));
  },

  async decideClinicAppointment(partnerId, id, status, reply) {
    await delay(150);
    const a = partnerId === MOCK_CLINIC.id ? store().appointments.find((x) => x.id === id && x.status === "requested") : undefined;
    if (!a) throw new Error("NOT_FOUND");
    a.status = status;
    if (reply?.trim()) a.reply = reply.trim();
    save();
  },

  async markClinicAppointmentAttendance(partnerId, id, attendance) {
    await delay(150);
    const a = partnerId === MOCK_CLINIC.id ? store().appointments.find((x) => x.id === id && x.status === "confirmed" && x.date <= isoDay(0)) : undefined;
    if (!a) throw new Error("NOT_FOUND");
    a.attendance = attendance;
    save();
  },

  async getClinicSchedule(partnerId) {
    await delay(100);
    if (partnerId !== MOCK_CLINIC.id) throw new Error("NOT_FOUND");
    const rows = store().clinicSchedule;
    return { rows: rows.map((r) => ({ ...r })), custom: rows.length > 0 };
  },

  async setClinicSchedule(partnerId, rows) {
    await delay(150);
    if (partnerId !== MOCK_CLINIC.id) throw new Error("NOT_FOUND");
    if (rows.length > 21) throw new ApiError(422, "VALIDATION_ERROR", "Those opening hours are not valid.", "mock");
    store().clinicSchedule = rows.map((r) => ({ ...r }));
    save();
  },

  async getClinicOpenSlots(code) {
    await delay(120);
    if (code.trim().toUpperCase() !== MOCK_CLINIC.code) throw new Error("NOT_FOUND");
    return mockOpenDays(store());
  },

  async adminListClinicApplications() {
    await delay(100);
    const a = store().clinicApplication;
    const rows: AdminApplication[] = a ? [{ id: a.id, label: a.label, kind: "clinic", city: "Indore", phone: "+918305420837", status: a.status, createdAt: a.createdAt }] : [];
    return rows;
  },

  async adminDecideClinicApplication(id, input) {
    await delay(150);
    const s = store();
    if (!s.clinicApplication || s.clinicApplication.id !== id || s.clinicApplication.status !== "pending") throw new Error("NOT_FOUND");
    s.clinicApplication.status = input.approve ? "approved" : "rejected";
    save();
    return input.approve ? MOCK_CLINIC.id : null;
  },

  async adminListPartners() {
    await delay(100);
    const rows: AdminPartner[] = [
      { id: MOCK_CLINIC.id, code: MOCK_CLINIC.code, label: MOCK_CLINIC.label, active: true, subscriptionTier: "clinic", subscriptionStatus: "trial", featured: false, hidden: false, phoneVerified: true, recentReports: 0 },
    ];
    return rows;
  },

  async adminSetPartnerLocation() {
    await delay(100);
  },

  async adminSetPartnerPhoneVerified() {
    await delay(100);
  },

  async adminClearPartnerReports() {
    await delay(100);
  },

  async applyToRegisterClinic(input) {
    await delay(250);
    const s = store();
    if (s.clinicApplication?.status === "pending") throw new Error("CONFLICT");
    s.clinicApplication = { id: `app-${Date.now()}`, label: input.label, status: "pending", createdAt: new Date().toISOString() };
    save();
    return s.clinicApplication.id;
  },

  async getMyClinicApplication() {
    await delay(100);
    return store().clinicApplication;
  },

  async openClinicInboxCase(partnerId, linkId) {
    await delay(300);
    const item = partnerId === MOCK_CLINIC.id ? store().clinicInbox.find((i) => i.id === linkId) : undefined;
    if (!item) throw new Error("NOT_FOUND");
    item.opened = true;
    item.lastOpenedAt = new Date().toISOString();
    save();
    return { caseReport: { ...(sampleCaseReport as unknown as CaseReport), case_id: "clinic-case" } };
  },
};

/**
 * Prototype-only controls. These exist so people can explore the demo (pick a
 * sample case, force a partial or failed run, skip the wait). They are NOT part
 * of the production-facing `AdvisorApi`; the UI reaches them only through
 * `src/lib/prototype.ts`, which is empty when a real backend is configured.
 */
export const prototypeControls: PrototypeControls = {
  listSampleCases(): SampleCase[] {
    return scenarioList.map((sc) => ({
      id: sc.id,
      title: scenarioBlurbs[sc.id].title,
      blurb: scenarioBlurbs[sc.id].blurb,
      ageYears: sc.seedCase.ageYears,
      sex: sc.seedCase.sex,
      documentCount: sc.documents.length,
    }));
  },

  async attachSampleRecords(caseId, scenario) {
    await delay(500);
    const sc = scenarios[scenario];
    const s = store();
    s.documents[caseId] = sc.documents.map((d) => ({ ...d }));
    patchCase(caseId, {
      // The title is the user's own; sample records never rename a case.
      scenario, ageYears: sc.seedCase.ageYears, sex: sc.seedCase.sex, specialtyLabel: sc.seedCase.specialtyLabel,
      documentCount: sc.documents.length,
    });
    return findCase(caseId)!;
  },

  setNextRunOutcome(caseId, outcome) {
    const s = store();
    if (outcome) s.pendingOutcome[caseId] = outcome;
    else delete s.pendingOutcome[caseId];
    save();
  },

  async skipToResults(runId) {
    const rec = store().runs[runId];
    if (rec) {
      rec.skipped = true;
      save();
    }
  },
};
