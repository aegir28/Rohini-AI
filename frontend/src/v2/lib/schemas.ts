import { z } from "zod/mini"; // the mini build: the full one is ~90 KB gzipped, this is a few KB
import { PARTIAL_BANNER, STAGE_CODES } from "./constants";


/**
 * Patient API contract (2.0). Wire schemas are snake_case and tolerant of extra keys (a newer backend may add fields);
 * `decode*` turns them into the camelCase shapes the UI uses. Nothing here names an internal component, specialist or
 * model: a response that carries such a field simply has it dropped.
 * Source of truth for the shapes: docs/v2/api-contract.md (backend) once it lands; until then docs/v2/01-production-plan.md.
 */
export const StageCodeSchema = z.enum(STAGE_CODES);

export interface Profile {
  id: string;
  name: string;
  /** Age in years, when known. */
  age: number | null;
  sex: "Female" | "Male" | "Other";
  owner: boolean;
  /** Avatar hue, derived from the id (stable across devices). */
  hue: number;
}

export { hueFor } from "./hue";

const ConsentWire = z.object({
  scope: z.optional(z.string()),
  current_version: z.string().check(z.minLength(1)),
  current_policy_version: z.string().check(z.minLength(1)),
  accepted: z.optional(z.boolean()),
  accepted_version: z.optional(z.string()),
  accepted_policy_version: z.optional(z.string()),
  accepted_at: z.optional(z.string()),
  requires_consent: z.optional(z.boolean()),
});
export interface ConsentStatus {
  current: { version: string; policyVersion: string };
  accepted: { version: string; acceptedAt: string } | null;
  /** True until the person has accepted the CURRENT version. Re-prompted only when the server bumps the version. */
  needsConsent: boolean;
  /** What was agreed and when (the server keeps the newest record; a demo keeps every one). */
  history: { id: string; version: string; policyVersion: string; scope: string; acceptedAt: string }[];
}
/** The consent scope the patient sees, kept in one place (the server's record is per account). */
export const CONSENT_SCOPE_LABEL = "Terms of use, privacy policy and AI-assisted information notice";
/** GET /consent/status (docs/v2/api-contract.md, section 1). */
export function decodeConsent(w: unknown): ConsentStatus {
  const p = ConsentWire.parse(w);
  const accepted = p.accepted_version && p.accepted_at ? { version: p.accepted_version, acceptedAt: p.accepted_at } : null;
  return {
    current: { version: p.current_version, policyVersion: p.current_policy_version },
    accepted,
    needsConsent: p.requires_consent ?? !p.accepted,
    history: accepted ? [{ id: "latest", version: accepted.version, policyVersion: p.accepted_policy_version ?? p.current_policy_version, scope: CONSENT_SCOPE_LABEL, acceptedAt: accepted.acceptedAt }] : [],
  };
}

export interface Onboarding {
  tutorialCompletedAt: string | null;
}
/** GET /onboarding/tutorial: `{ completed, completed_at? }`. */
export const decodeOnboarding = (w: unknown): Onboarding => {
  const p = z.object({ completed: z.boolean(), completed_at: z.optional(z.string()) }).parse(w);
  return { tutorialCompletedAt: p.completed ? (p.completed_at ?? "completed") : null };
};

export interface Pack {
  id: string;
  credits: number;
  label: string;
  priceRupees: number;
}
export interface CreditsInfo {
  balance: number;
  /** Payments are switched on only when the server says so. */
  canBuy: boolean;
  packs: Pack[];
  recent: { delta: number; reason: string; createdAt: string }[];
  /** Present only when Google Play Billing is switched on for the Android app. */
  play?: { accountId: string; products: { packId: string; productId: string }[] } | null;
}

export const ReportStatusSchema = z.enum(["processing", "ready", "partial", "failed"]);
export type ReportStatus = z.infer<typeof ReportStatusSchema>;
export interface ReportListItem {
  caseId: string;
  profileId: string;
  title: string;
  status: ReportStatus;
  createdAt: string;
  fileCount: number;
  questionsLeft: number | null;
}
const CaseSummaryWire = z.object({
  id: z.string(),
  title: z.optional(z.string()),
  concern: z.optional(z.string()),
  status: z.enum(["draft", "awaiting_upload", "processing", "complete", "partial", "failed"]),
  document_count: z._default(z.int(), 0),
  updated_at: z.string(),
  person_id: z.optional(z.string()),
});
const CASE_STATUS: Record<string, ReportStatus | null> = { complete: "ready", partial: "partial", processing: "processing", failed: "failed", draft: null, awaiting_upload: null };
/** GET /cases?person_id=: a case that has not been sent yet (a draft with staged files) is not a report, so it is left out. */
export const decodeCaseList = (w: unknown, profileId: string): ReportListItem[] =>
  z
    .array(CaseSummaryWire)
    .parse(w)
    .flatMap((c) => {
      const status = CASE_STATUS[c.status];
      if (!status) return [];
      return [{ caseId: c.id, profileId: c.person_id ?? profileId, title: (c.title ?? c.concern ?? "Your report").slice(0, 120), status, createdAt: c.updated_at, fileCount: c.document_count, questionsLeft: null }];
    });

/** The progress feed: generic stage events only. The screen derives everything it shows from `events` (never from a timer). */
export interface ProgressEvent {
  seq: number;
  stage: z.infer<typeof StageCodeSchema>;
  at: string;
}
export interface ProgressFeed {
  caseId: string;
  state: "running" | "complete" | "partial" | "failed";
  events: ProgressEvent[];
  /** Set while the run is going but one document could not be read fully; the finished report carries a note. */
  notice: "partial" | null;
  /** Optional server-computed percentage; when absent it is derived from the highest stage event. */
  percent: number | null;
  /** Only when `state` is `failed`: the one fixed, patient-safe sentence the server sends (no cause, no internals). */
  failureMessage: string | null;
}
const ProgressWire = z.object({
  state: z.enum(["not_started", "in_progress", "ready", "failed"]),
  stage_code: z.optional(z.string()),
  step: z.optional(z.int()),
  total_steps: z.optional(z.int()),
  percent_from_events: z.optional(z.nullable(z.number().check(z.gte(0), z.lte(100)))),
  events: z._default(z.array(z.object({ seq: z.int(), stage_code: z.string(), at: z.string() })), []),
  notice: z.optional(z.nullable(z.enum(["partial"]))),
  failure_message: z.optional(z.nullable(z.string().check(z.maxLength(400)))),
});
/** GET /cases/{id}/progress (contract section 5). `failed` is a state, not a stage, so it never counts as progress. */
export const decodeProgress = (w: unknown, caseId: string): ProgressFeed => {
  const p = ProgressWire.parse(w);
  const events = p.events.flatMap((e) => {
    const stage = StageCodeSchema.safeParse(e.stage_code);
    return stage.success ? [{ seq: e.seq, stage: stage.data, at: e.at }] : [];
  });
  const state = p.state === "ready" ? "complete" : p.state === "failed" ? "failed" : "running";
  return { caseId, state, events, notice: p.notice ?? null, percent: p.percent_from_events ?? null, failureMessage: state === "failed" ? (p.failure_message ?? null) : null };
};

/** The patient-safe report: a summary and two sets of questions. Nothing else is ever sent to a patient. */
export interface SummaryItem {
  text: string;
  /** Only ever "uncertain" or "missing". */
  flag: "uncertain" | "missing" | null;
  /** Where the line comes from, when the server (or the demo) says. */
  source: SummarySource | null;
}
/**
 * you = what the person told us; documents = read from their documents; calculated = worked out from numbers;
 * interpretation = Rohini's reading; your_information = the server's "from what you shared" (it does not separate the first two);
 * reference = general background.
 */
export type SummarySource = "you" | "documents" | "calculated" | "interpretation" | "your_information" | "reference";
const SOURCES: readonly string[] = ["you", "documents", "calculated", "interpretation", "your_information", "reference"];
export interface PatientReport {
  caseId: string;
  profileId: string;
  title: string;
  generatedAt: string;
  summary: SummaryItem[];
  questionsCurrentDoctor: string[];
  questionsSecondOpinion: string[];
  /** True when one or more documents could not be read clearly. `partialNote` is the words to show for it. */
  partial: boolean;
  partialNote: string | null;
  /** How soon to get help, from the report's warning-sign check: "emergency" (call 112 now), "today" (see a doctor today) or null. */
  urgency: "emergency" | "today" | null;
  questionsLeft: number;
  questionLimit: number;
}
const Line = z.object({ id: z.optional(z.string()), text: z.string().check(z.minLength(1)), flag: z.optional(z.string()), source: z.optional(z.string()) });
const ReportWire = z.object({
  case_id: z.string(),
  generated_at: z.string(),
  summary: z.array(Line),
  questions_current_doctor: z.array(Line),
  questions_second_opinion: z.array(Line),
  partial: z.optional(z.boolean()),
  urgency: z.optional(z.nullable(z.enum(["emergency", "today"]))),
});
/**
 * GET /cases/{id}/report (contract section 6) holds only the summary and the two question lists. The title comes from
 * the case and the allowance from the follow-up chat, so the caller passes them in.
 */
export const decodeReport = (w: unknown, extra: { profileId: string; title: string; questionsLeft: number; questionLimit: number }): PatientReport => {
  const p = ReportWire.parse(w);
  return {
    caseId: p.case_id,
    profileId: extra.profileId,
    title: extra.title,
    generatedAt: p.generated_at,
    summary: p.summary.map((l) => ({ text: l.text, flag: l.flag === "uncertain" || l.flag === "missing" ? l.flag : l.flag ? "uncertain" : null, source: l.source && SOURCES.includes(l.source) ? (l.source as SummarySource) : null })),
    questionsCurrentDoctor: p.questions_current_doctor.map((l) => l.text),
    questionsSecondOpinion: p.questions_second_opinion.map((l) => l.text),
    partial: p.partial === true,
    partialNote: p.partial === true ? PARTIAL_BANNER : null,
    urgency: p.urgency ?? null,
    questionsLeft: extra.questionsLeft,
    questionLimit: extra.questionLimit,
  };
};

export interface FollowUpMessage {
  id: string;
  role: "user" | "assistant";
  text: string;
  urgent: boolean;
  createdAt: string;
  ref: string | null;
}
/** The follow-up conversation. `remaining` and `limit` come from the server and are the only counters the UI shows. */
export interface FollowUp {
  messages: FollowUpMessage[];
  remaining: number;
  limit: number;
}
const MsgWire = z.object({
  id: z.string(),
  role: z.enum(["user", "assistant"]),
  text: z.string(),
  kind: z.optional(z.string()),
  urgent: z.optional(z.boolean()),
  created_at: z.string(),
  ref: z.optional(z.nullable(z.string())),
});
const FollowWire = z.object({ messages: z._default(z.array(MsgWire), []), remaining: z.int().check(z.gte(0)), limit: z.int().check(z.gte(1)) });
export const decodeFollowUp = (w: unknown): FollowUp => {
  const p = FollowWire.parse(w);
  return {
    remaining: p.remaining,
    limit: p.limit,
    // `section` (which part of the report an answer came from) names internal sections, so it is never shown.
    messages: p.messages.filter((m) => m.kind !== "question" || m.role === "user").map((m) => ({ id: m.id, role: m.role, text: m.text, urgent: m.urgent ?? m.kind === "urgent", createdAt: m.created_at, ref: m.ref ?? null })),
  };
};

export interface UploadedFile {
  id: string;
  name: string;
  sizeBytes: number;
  kind: "pdf" | "image";
}

export interface DataExportSummary {
  profiles: number;
  reports: number;
  generatedAt: string;
}
