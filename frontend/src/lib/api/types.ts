import type { CaseReport } from "@/domain/case-report";
import type {
  AdminTicket,
  ConsentWithdrawal,
  DataExport,
  DeletionReceipt,
  NewTicket,
  SupportTicket,
  TicketStatus,
} from "./http/data-rights";
import type { CaseFacts, FactReview, FactState } from "@/domain/case-facts";
import type { CreatedShareLink, ShareLinkFeedback, ShareLinkSummary, SharedCase } from "@/domain/case-share";
import type { CodeChecked, CodeRedeemed, LeadAction, NearbyPartner, ReportReason } from "@/domain/partners";
import type { AdminApplication, AdminPartner, DecideApplicationInput } from "@/domain/admin-partners";
import type {
  Appointment,
  AppointmentRequestInput,
  Attendance,
  ClinicAppointment,
  ClinicApplication,
  ClinicApplicationInput,
  ClinicSchedule,
  OpenDay,
  ScheduleRow,
} from "@/domain/appointments";
import type { ClinicBilling, ClinicLookup, ClinicStats, ClinicSummary, InboxItem, SubscriptionStatus } from "@/domain/clinic";
import type {
  AnalysisRun,
  CaseOverview,
  CaseSummary,
  Comparison,
  CreditCurrency,
  CreditOrder,
  CreditPaid,
  CreditPaymentProof,
  CreditsSummary,
  PlayConfirmed,
  CrossReviewData,
  DocumentItem,
  EvidenceData,
  EvidenceReviewData,
  EvidenceReviewResult,
  ChatHistory,
  NewCaseInput,
  NewPersonInput,
  PeopleList,
  HealthBook,
  Person,
  PersonPatch,
  PatientReport,
  PerspectivesData,
  Question,
  ReportLanguage,
  QuestionStatus,
  SafetyCheckResult,
  SecondOpinionState,
  Synthesis,
  TimelineData,
  Trace,
} from "@/domain/types";

/** What a person decided about one item of prescription evidence. */
export interface EvidenceReviewInput {
  itemKind: "mark" | "line";
  action: "confirm" | "correct" | "reject";
  expectedVersion: number;
  corrected?: Record<string, unknown>;
  note?: string;
}

export interface SafetyCheckInput {
  text: string;
  /** Symptoms the person ticked as happening right now. */
  currentSymptoms: string[];
}

/**
 * The only surface the UI uses to talk to "the backend". This is the PRODUCTION
 * contract: it contains nothing that is specific to the mock. Demo-only controls
 * live in `src/lib/prototype.ts`.
 *
 * Every response is validated against the Zod schemas in `src/domain/schemas.ts`
 * by `src/lib/api/validate.ts` before it reaches the UI.
 *
 * The mock implementation lives in src/mocks. The FastAPI client will
 * implement this exact interface (see docs/frontend-data-contract.md).
 *
 * Endpoint mapping (blueprint API structure, /api/v1):
 *   listCases/getCase/createCase  → GET/POST /cases, GET /cases/{id}
 *   safetyCheck                   → POST /cases/{id}/safety-check
 *   getDocuments/uploadDocument   → GET /cases/{id}/documents, upload-url + complete
 *   startAnalysis/getRun          → POST /cases/{id}/analysis, GET /analysis/{run_id}
 *   getTimeline                   → GET /cases/{id}/timeline
 *   getPerspectives/…             → GET /runs/{run_id}/perspectives
 *   getReport                     → GET /runs/{run_id}/report
 *   getQuestions                  → GET /runs/{run_id}/questions
 *   getTrace                      → GET /runs/{run_id}/trace/{item_id}
 *   submitSecondOpinion/…         → POST /cases/{id}/second-opinions, GET /cases/{id}/comparison
 */
/** One finished review of a case: Report v1, v2, v3 ... */
export interface ReportVersion {
  version: number;
  runId: string;
  createdAt?: string;
  mode: "first" | "quick" | "full";
  note?: string;
}
export type ReanalysisMode = "auto" | "quick" | "full";

/** Administrator-only shapes (the backend answers 404 to everyone else). */
export interface AdminErrorInput {
  caseId?: string;
  runId?: string;
  section?: string;
  mistake: string;
  note?: string;
}
export interface AdminErrorReport {
  id: string;
  created_at: string;
  case_id?: string | null;
  run_id?: string | null;
  section?: string | null;
  mistake: string;
  note?: string | null;
  status: string;
  draft_case?: string | null;
}
export interface AdminFullAnalysis {
  run_id: string;
  artifacts: { kind: string; key: string; status: string; payload: Record<string, unknown> }[];
}
export interface AdminErrorStats {
  auto_corrected: { day: string; code: string; count: number }[];
  reported: { day: string; code: string; count: number }[];
  mistake_codes: string[];
}

/** Gold-set accuracy per field: shown facts, how many were right, and how many of the facts in the documents were shown. */
export interface AccuracyField {
  shown: number;
  correct: number;
  present: number;
  found: number;
  accuracy: number | null;
  coverage: number | null;
}
export interface AdminAccuracyRun {
  created_at: string;
  git_sha: string;
  cases: number;
  passed: boolean;
  scores: {
    overall?: {
      accuracy: number | null;
      coverage: number | null;
      completeness?: number | null;
      contradictions?: number;
      fields: Record<string, AccuracyField>;
    };
    by_case_type?: Record<string, { cases: number; accuracy: number | null; coverage: number | null; completeness?: number | null }>;
    specialists?: {
      cases: number;
      recall: number | null;
      precision: number | null;
      pack_recall: number | null;
      flagged: string[];
      min_precision: number;
      specialties: Record<string, { cases: number; recall: number | null; precision: number | null; pack_recall: number | null; flagged: boolean }>;
    };
    hallucinations?: string[];
    lab_range_status_accuracy?: number | null;
    medicine_purpose_accuracy?: number | null;
    top_errors?: [string, number][];
  };
}
export interface AdminAccuracy {
  runs: AdminAccuracyRun[];
  ratings: { day: string; rating: "correct" | "minor_error" | "major_error"; count: number }[];
}
export type RegistryName = "medicines" | "lab_ranges" | "red_flags" | "case_types" | "specialist_packs" | "must_not_miss";
export interface RegistryItem {
  key: string;
  name: string;
  group: string;
  status: "draft" | "approved";
  text: string;
  watch: string;
  note?: string | null;
}
export type AdminRegistries = Record<RegistryName, RegistryItem[]>;
export interface SampleQueueItem {
  run_id: string;
  case_id?: string | null;
  created_at: string;
  title?: string | null;
  in_short: string[];
}
export type SampleRating = "correct" | "minor_error" | "major_error";
export interface SampleRatingRow {
  id: string;
  created_at: string;
  run_id: string;
  rating: SampleRating;
  comment?: string | null;
  status: string;
  draft_case?: string | null;
}

export interface AdvisorApi {
  listCases(): Promise<CaseSummary[]>;
  getCase(caseId: string): Promise<CaseSummary | null>;
  getCaseOverview(caseId: string): Promise<CaseOverview | null>;
  createCase(input: NewCaseInput): Promise<CaseSummary>;
  /** PATCH /cases/{id}: changes only the visible name; the id, code, links and documents are untouched. */
  renameCase(caseId: string, title: string): Promise<CaseSummary>;
  deleteCase(caseId: string): Promise<void>;
  /**
   * POST /me/account-deletion: removes the signed-in person's account and everything stored (Google Play requires this).
   * Resolves with the deletion receipt (what was removed, what is kept and why), or null if the server sent none.
   */
  deleteAccount(): Promise<DeletionReceipt | null>;
  /** GET /me/data-export: everything held about the signed-in person as one readable JSON file. */
  exportMyData(): Promise<DataExport>;
  /** POST /me/consent/withdraw: revoke share links, stop notices and reminders, clear the app consent. */
  withdrawAllConsents(): Promise<ConsentWithdrawal>;
  /** POST /me/support-tickets: a privacy concern, a wrong report or a correction request. Resolves with the ticket id. */
  createSupportTicket(input: NewTicket): Promise<string>;
  /** GET /me/support-tickets: my requests and their status. */
  listMySupportTickets(): Promise<SupportTicket[]>;
  /** GET /admin/support-tickets (administrators only). */
  listAdminSupportTickets(): Promise<AdminTicket[]>;
  /** PATCH /admin/support-tickets/{id} (administrators only): the status and a short answer the person can see. */
  updateAdminSupportTicket(id: string, input: { status: TicketStatus; resolution?: string }): Promise<void>;
  /** POST /me/push-devices: this phone gets a "your summary is ready" notice. `locale` picks the notice's language. */
  registerPushDevice(token: string, locale: "en" | "hi" | "hinglish"): Promise<void>;
  /** POST /me/push-devices/remove: this phone stops getting notices (the token is in the body, never the URL). */
  unregisterPushDevice(token: string): Promise<void>;
  /** PUT /cases/{id}/report-language: the language of the next report. */
  setReportLanguage(caseId: string, language: ReportLanguage): Promise<CaseSummary>;
  safetyCheck(input: SafetyCheckInput): Promise<SafetyCheckResult>;

  getDocuments(caseId: string): Promise<DocumentItem[]>;
  /**
   * `blob` is the real file. The mock ignores it; the HTTP implementation requires it (it uploads straight to
   * private storage through a short-lived signed URL, then asks the backend to validate it).
   */
  uploadDocument(caseId: string, file: { name: string; sizeKb: number; blob?: Blob }): Promise<DocumentItem>;
  removeDocument(caseId: string, docId: string): Promise<void>;
  /** GET /cases/{id}/documents/{doc}/view-url: a short-lived address to show an X-ray or photo, or null (the demo has none). */
  getDocumentViewUrl(caseId: string, docId: string): Promise<string | null>;
  /** GET /cases/{id}/chat: the questions asked about this case, the answers, and how many questions are left. */
  getCaseChat(caseId: string): Promise<ChatHistory>;
  /** POST /cases/{id}/chat: ask one short question. Resolves with the messages it added; never an error text. */
  askAboutCase(caseId: string, message: string, language?: ReportLanguage): Promise<ChatHistory>;
  /** GET /credits: how many credits the person has, the packs on sale, and whether buying is available. */
  getCredits(): Promise<CreditsSummary>;
  /** POST /credits/orders: start buying one plan in a currency (the server sets the price); resolves with what the payment window needs. */
  createCreditOrder(packId: string, currency: CreditCurrency): Promise<CreditOrder>;
  /** POST /credits/confirm: after the payment window, prove the payment so the credits are added (once). */
  confirmCreditPayment(proof: CreditPaymentProof): Promise<CreditPaid>;
  /** POST /credits/play/confirm: the Android app reports a Google Play purchase; the server asks Google and adds the reports once. */
  confirmPlayPurchase(productId: string, purchaseToken: string): Promise<PlayConfirmed>;
  /** GET /people: the owner and the family members the account looks after. */
  listPeople(): Promise<PeopleList>;
  /** POST /people: add a family member (needs the permission tick; adds once per key). */
  addPerson(input: NewPersonInput): Promise<Person>;
  /** PATCH /people/{id}: change a name, sex, age or pregnancy status. */
  updatePerson(personId: string, patch: PersonPatch): Promise<Person>;
  /** DELETE /people/{id}: remove a family member (their earlier cases stay). */
  removePerson(personId: string): Promise<void>;
  /** GET /people/{id}/health-book: what all of one person's finished reports say, in one place, in the asked language. */
  getHealthBook(personId: string, lang: "en" | "hi" | "hinglish"): Promise<HealthBook>;
  /** GET /cases/{id}/evidence: printed prescription lines and marks seen on the page, with the person's review of each. */
  getEvidenceReview(caseId: string): Promise<EvidenceReviewData>;
  /** POST /cases/{id}/evidence/{doc}/items/{item}/review: confirm, correct or reject one item (appended to a trail). */
  reviewEvidenceItem(caseId: string, docId: string, itemId: string, input: EvidenceReviewInput): Promise<EvidenceReviewResult>;

  startAnalysis(caseId: string): Promise<{ runId: string }>;
  /** POST /analysis/{run}/resume: carry on a run that stopped; the steps already done are not redone. */
  resumeAnalysis(runId: string): Promise<void>;
  getRun(runId: string): Promise<AnalysisRun | null>;

  getTimeline(caseId: string): Promise<TimelineData | null>;
  getPerspectives(caseId: string): Promise<PerspectivesData | null>;
  getEvidence(caseId: string): Promise<EvidenceData | null>;
  getCrossReview(caseId: string): Promise<CrossReviewData | null>;
  getSynthesis(caseId: string): Promise<Synthesis | null>;
  getReport(caseId: string): Promise<PatientReport | null>;
  /** GET /cases/{id}/results/case-report: the case-model report (case_report.v3), or null when there is none. */
  getCaseReport(caseId: string): Promise<CaseReport | null>;
  /** GET /analysis/{run}/case-report: the final case report, or its early preview while the run is going, or null. */
  getRunCaseReport(runId: string): Promise<CaseReport | null>;
  /** POST /cases/{id}/reanalysis: review the case again with the newest checks. `quick` reuses the cached reading. */
  startReanalysis(caseId: string, input: { note?: string; mode: ReanalysisMode }): Promise<{ runId: string; mode: "quick" | "full" }>;
  /** GET /cases/{id}/report-versions: the finished reviews, oldest first. */
  listReportVersions(caseId: string): Promise<ReportVersion[]>;
  /** GET /analysis/{run}/what-changed: what is different from the review before it, in simple words (or null). */
  getWhatChanged(runId: string): Promise<string[] | null>;
  /** GET /admin/me: true only for an administrator (the backend answers 404 to everyone else, which reads as false). */
  getAdminStatus(): Promise<boolean>;
  reportAdminError(input: AdminErrorInput): Promise<{ id: string }>;
  getAdminErrorStats(days: number): Promise<AdminErrorStats>;
  listAdminErrorReports(): Promise<AdminErrorReport[]>;
  adminReanalyze(caseIds: string[], mode: "quick" | "full"): Promise<Record<string, string>>;
  /** GET /admin/accuracy: gold-set accuracy and coverage over time, and the doctors' ratings (administrators only). */
  getAdminAccuracy(days: number): Promise<AdminAccuracy>;
  /** GET /admin/registries: every reviewable registry item with its status (administrators only). */
  listAdminRegistries(): Promise<AdminRegistries>;
  /** PUT /admin/registries/{registry}/{item}: approve an item or put it back to draft (administrators only). */
  reviewAdminRegistryItem(registry: RegistryName, item: string, status: "draft" | "approved", note?: string): Promise<void>;
  /** GET /admin/sample-queue: random synthetic reports waiting for a doctor's rating (administrators only). */
  getAdminSampleQueue(limit?: number): Promise<SampleQueueItem[]>;
  /** POST /admin/sample-ratings: a doctor rates a report (administrators only). */
  rateAdminSample(input: { runId: string; caseId?: string; rating: SampleRating; comment?: string }): Promise<{ id: string }>;
  /** GET /admin/sample-ratings: the doctors' ratings, newest first (administrators only). */
  listAdminSampleRatings(): Promise<SampleRatingRow[]>;
  /** POST /admin/sample-ratings/{id}/mark: note that a rating became a regression case (administrators only). */
  markAdminSampleRating(id: string, status: "new" | "regression_drafted" | "closed", draftCase?: string): Promise<void>;
  /** POST /cases/{id}/report-downloads: log that the report was downloaded (case, version, person, time). `full` is admin only. */
  logReportDownload(caseId: string, input: { runId?: string; version?: number; kind: "user" | "full" }): Promise<void>;
  /** GET /admin/runs/{run}/full-analysis: everything stored for a run (administrators only). */
  getAdminFullAnalysis(runId: string): Promise<AdminFullAnalysis>;
  getQuestions(caseId: string): Promise<Question[] | null>;
  updateQuestion(caseId: string, questionId: string, patch: { status?: QuestionStatus; note?: string }): Promise<Question>;
  getTrace(caseId: string, itemId: string): Promise<Trace | null>;

  getSecondOpinion(caseId: string): Promise<SecondOpinionState>;
  /**
   * `blob` is the second doctor's file. The mock ignores it; the HTTP implementation uploads it (marked as a second
   * opinion, never mixed into the person's records) and starts the comparison with the first analysis.
   */
  submitSecondOpinion(caseId: string, file: { name: string; blob?: Blob }): Promise<SecondOpinionState>;
  getComparison(caseId: string): Promise<Comparison | null>;

  /** POST /cases/{id}/share-links: a no-login link a doctor can open. The token is returned once, here. */
  createShareLink(caseId: string, input: { runId: string; hours?: number; maxViews?: number; note?: string }): Promise<CreatedShareLink>;
  /** GET /cases/{id}/share-links: the links made for this case (never the token again). */
  listShareLinks(caseId: string): Promise<ShareLinkSummary[]>;
  /** DELETE /cases/{id}/share-links/{linkId}: stops the link working at once. */
  revokeShareLink(caseId: string, linkId: string): Promise<void>;
  /** GET /cases/{id}/share-links/feedback: ratings doctors have left on this case's links. */
  listShareFeedback(caseId: string): Promise<ShareLinkFeedback[]>;
  /** GET /shared/{token}: no sign-in needed. Thrown as ApiError(404) when the link is no longer available. */
  openSharedCase(token: string): Promise<SharedCase>;
  /** POST /shared/{token}/feedback: a doctor's anonymous rating (at most one per link, the latest kept). */
  submitSharedCaseFeedback(token: string, input: { rating: "accurate" | "needs_correction" | "not_useful"; note?: string }): Promise<void>;
  /** GET /shared/{token}/facts: the key facts a doctor can confirm. ApiError(404) when the link is gone or the feature is off. */
  listSharedCaseFacts(token: string): Promise<CaseFacts>;
  /** PUT /shared/{token}/facts/{key}: one fact is confirmed, corrected (a short typed value) or marked not sure. */
  answerSharedCaseFact(token: string, key: string, input: { state: FactState; correction?: string }): Promise<void>;
  /** POST /shared/{token}/facts/overall: "Looks right overall" confirms every fact not yet answered. */
  confirmSharedCaseOverall(token: string): Promise<void>;
  /** GET /cases/{id}/share-links/fact-review: what a doctor confirmed or corrected. ApiError(404) when there is none or the feature is off. */
  getCaseFactReview(caseId: string): Promise<FactReview>;

  /** POST /partners/check: what a partner code would give, without redeeming it. No offer for an invalid code (no oracle). */
  checkPartnerCode(code: string): Promise<CodeChecked>;
  /** POST /partners/redeem: redeem a partner code (once per account, ever). */
  redeemPartnerCode(code: string): Promise<CodeRedeemed>;
  /** GET /partners/nearby: tied-up hospitals, clinics, labs and doctors near a point, featured ones first. */
  getNearbyPartners(lat: number, lng: number, radiusKm?: number): Promise<NearbyPartner[]>;
  /** POST /partners/{id}/lead: records a tap on a partner's card (a billable lead for that partner). */
  recordPartnerLead(partnerId: string, action: LeadAction): Promise<void>;
  /** POST /partners/{id}/report: tell us a listing is wrong (no answer, wrong details, closed). Three accounts hide it. */
  reportPartner(partnerId: string, reason: ReportReason): Promise<void>;
  /** GET /clinic/me: the clinics this account belongs to (empty for almost everyone). */
  getMyClinics(): Promise<ClinicSummary[]>;
  /** GET /clinic/lookup: a clinic's name from the code on its QR sign; rejects if it is not taking cases. */
  lookupClinic(code: string): Promise<ClinicLookup>;
  /** POST /clinic/send: send one of your own finished cases to a clinic, with your consent and an optional label
   * (a name or phone ending) so reception can find you. Rejects if the clinic is not taking cases. */
  sendCaseToClinic(code: string, caseId: string, runId: string, label?: string): Promise<void>;
  /** GET /clinic/{id}/stats: the clinic's own numbers for the last 30 days (members only). */
  getClinicStats(partnerId: string): Promise<ClinicStats>;
  /** GET /clinic/{id}/billing: the clinic's own plan (status, trial end, paid-through, invoices; no price). Members only. */
  getClinicBilling(partnerId: string): Promise<ClinicBilling>;
  /** POST /clinic/{id}/billing/play/confirm: report a Google Play subscription purchase; the server asks Google. */
  confirmClinicPlaySubscription(partnerId: string, productId: string, token: string): Promise<SubscriptionStatus>;
  /** GET /clinic/{id}/inbox: cases patients have sent to this clinic, newest first (members only). */
  getClinicInbox(partnerId: string): Promise<InboxItem[]>;
  /** GET /clinic/{id}/inbox/{link}: open one case a patient sent (members only). */
  openClinicInboxCase(partnerId: string, linkId: string): Promise<SharedCase>;
  /** POST /appointments: ask a clinic for a day and a part of the day, with consent; resolves to the request's id.
   * Rejects if the clinic is not taking patients (404), or the day or slot is not valid. */
  requestAppointment(input: AppointmentRequestInput): Promise<string>;
  /** GET /appointments: this account's own requests and the clinics' answers. */
  getMyAppointments(): Promise<Appointment[]>;
  /** POST /appointments/{id}/cancel: cancel one of your own requests that is waiting or confirmed. */
  cancelAppointment(id: string): Promise<void>;
  /** GET /clinic/{id}/appointments: this clinic's requests, waiting ones first (members only). */
  getClinicAppointments(partnerId: string): Promise<ClinicAppointment[]>;
  /** POST /clinic/{id}/appointments/{request}/decision: confirm or decline a waiting request, with an optional note. */
  decideClinicAppointment(partnerId: string, id: string, status: "confirmed" | "declined", reply?: string): Promise<void>;
  /** POST /clinic/{id}/appointments/{request}/attendance: mark a confirmed appointment whose day has come (members only). */
  markClinicAppointmentAttendance(partnerId: string, id: string, attendance: Attendance): Promise<void>;
  /** GET /clinic/{id}/schedule: when this clinic takes requests; `custom` false means open every day (members only). */
  getClinicSchedule(partnerId: string): Promise<ClinicSchedule>;
  /** PUT /clinic/{id}/schedule: replace the opening hours; an empty list means open every day (members only). */
  setClinicSchedule(partnerId: string, rows: ScheduleRow[]): Promise<void>;
  /** GET /clinic/slots?code=: which parts of the next 14 days a clinic can still take; rejects (404) when it takes no patients. */
  getClinicOpenSlots(code: string): Promise<OpenDay[]>;
  /** POST /clinic/apply: ask to register a clinic, hospital, lab or doctor; a person checks it before it is listed. */
  applyToRegisterClinic(input: ClinicApplicationInput): Promise<string>;
  /** Owner only (the server answers 404 to anyone else). GET /admin/applications: clinic applications, waiting first. */
  adminListClinicApplications(): Promise<AdminApplication[]>;
  /** POST /admin/applications/{id}/decision: approve (resolves to the new clinic's id) or reject (null). */
  adminDecideClinicApplication(id: string, input: DecideApplicationInput): Promise<string | null>;
  /** GET /admin/partners: every partner with its plan, reports and whether its phone is verified. */
  adminListPartners(): Promise<AdminPartner[]>;
  /** PUT /admin/partners/{id}/location: place a partner on the map (no location means not shown in nearby care). */
  adminSetPartnerLocation(id: string, lat: number, lng: number): Promise<void>;
  /** PUT /admin/partners/{id}/phone-verified: confirm that the partner's phone number answers. */
  adminSetPartnerPhoneVerified(id: string, verified: boolean): Promise<void>;
  /** DELETE /admin/partners/{id}/reports: clear reports and show the partner in nearby care again. */
  adminClearPartnerReports(id: string): Promise<void>;
  /** GET /clinic/application: this account's latest application, or null if it never applied. */
  getMyClinicApplication(): Promise<ClinicApplication | null>;
}
