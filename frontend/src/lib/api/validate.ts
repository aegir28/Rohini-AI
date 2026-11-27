import { z } from "zod";
import { CaseReportSchema } from "@/domain/case-report";
import { CaseFactsSchema, FactReviewSchema } from "@/domain/case-facts";
import { CreatedShareLinkSchema, ShareLinkFeedbackSchema, ShareLinkSummarySchema, SharedCaseSchema } from "@/domain/case-share";
import { CodeCheckedSchema, CodeRedeemedSchema, NearbyPartnerSchema } from "@/domain/partners";
import { AdminApplicationSchema, AdminPartnerSchema } from "@/domain/admin-partners";
import { AppointmentSchema, ClinicAppointmentSchema, ClinicApplicationSchema, ClinicScheduleSchema, OpenDaySchema } from "@/domain/appointments";
import {
  ClinicBillingSchema,
  ClinicLookupSchema,
  ClinicStatsSchema,
  ClinicSummarySchema,
  InboxItemSchema,
  SubscriptionStatusSchema,
} from "@/domain/clinic";
import {
  AnalysisRunSchema,
  CaseOverviewSchema,
  CaseSummarySchema,
  ChatHistorySchema,
  ComparisonSchema,
  CrossReviewDataSchema,
  DocumentItemSchema,
  EvidenceDataSchema,
  EvidenceReviewDataSchema,
  EvidenceReviewResultSchema,
  PatientReportSchema,
  PeopleListSchema,
  HealthBookSchema,
  CreditsSummarySchema,
  CreditOrderSchema,
  CreditPaidSchema,
  PlayConfirmedSchema,
  PersonSchema,
  PerspectivesDataSchema,
  QuestionSchema,
  SafetyCheckResultSchema,
  SecondOpinionStateSchema,
  StartAnalysisResultSchema,
  SynthesisSchema,
  TimelineDataSchema,
  TraceSchema,
} from "@/domain/schemas";
import type { AdvisorApi } from "./types";

/**
 * Runtime contract validation for the API boundary.
 *
 * ONE place declares which schema each `AdvisorApi` response must satisfy, and
 * ONE wrapper enforces it. Malformed data (from the mock today, from the real
 * backend tomorrow) throws a `ContractError` here and never reaches a screen;
 * the data hooks surface it as the normal error state.
 *
 * Methods that return nothing (`deleteCase`, `removeDocument`) have no schema.
 */

export class ContractError extends Error {
  constructor(
    readonly method: string,
    readonly detail: string,
  ) {
    super(`Response from ${method}() does not match its contract:\n${detail}`);
    this.name = "ContractError";
  }
}

type ResponseSchemas = { [K in keyof AdvisorApi]?: z.ZodType };

export const RESPONSE_SCHEMAS: ResponseSchemas = {
  listCases: z.array(CaseSummarySchema),
  getCase: CaseSummarySchema.nullable(),
  getCaseOverview: CaseOverviewSchema.nullable(),
  createCase: CaseSummarySchema,
  renameCase: CaseSummarySchema,
  setReportLanguage: CaseSummarySchema,
  getDocumentViewUrl: z.string().nullable(),
  getCaseChat: ChatHistorySchema,
  askAboutCase: ChatHistorySchema,
  getCredits: CreditsSummarySchema,
  createCreditOrder: CreditOrderSchema,
  confirmCreditPayment: CreditPaidSchema,
  confirmPlayPurchase: PlayConfirmedSchema,
  listPeople: PeopleListSchema,
  getHealthBook: HealthBookSchema,
  addPerson: PersonSchema,
  updatePerson: PersonSchema,
  getEvidenceReview: EvidenceReviewDataSchema,
  reviewEvidenceItem: EvidenceReviewResultSchema,
  safetyCheck: SafetyCheckResultSchema,
  getDocuments: z.array(DocumentItemSchema),
  uploadDocument: DocumentItemSchema,
  startAnalysis: StartAnalysisResultSchema,
  getRun: AnalysisRunSchema.nullable(),
  getTimeline: TimelineDataSchema.nullable(),
  getPerspectives: PerspectivesDataSchema.nullable(),
  getEvidence: EvidenceDataSchema.nullable(),
  getCrossReview: CrossReviewDataSchema.nullable(),
  getSynthesis: SynthesisSchema.nullable(),
  getReport: PatientReportSchema.nullable(),
  getCaseReport: CaseReportSchema.nullable(),
  getRunCaseReport: CaseReportSchema.nullable(),
  startReanalysis: z.object({ runId: z.string().min(1), mode: z.enum(["quick", "full"]) }),
  listReportVersions: z.array(
    z.object({ version: z.number(), runId: z.string(), createdAt: z.string().optional(), mode: z.enum(["first", "quick", "full"]), note: z.string().optional() }),
  ),
  getWhatChanged: z.array(z.string()).nullable(),
  getAdminStatus: z.boolean(),
  reportAdminError: z.object({ id: z.string() }),
  getAdminErrorStats: z.object({
    auto_corrected: z.array(z.object({ day: z.string(), code: z.string(), count: z.number() })),
    reported: z.array(z.object({ day: z.string(), code: z.string(), count: z.number() })),
    mistake_codes: z.array(z.string()),
  }),
  exportMyData: z.object({ text: z.string(), sections: z.array(z.object({ key: z.string(), count: z.number() })) }),
  withdrawAllConsents: z.object({ shareLinksRevoked: z.number(), noticeDevicesRemoved: z.number(), remindersStopped: z.number(), appConsentCleared: z.boolean() }),
  createSupportTicket: z.string(),
  listMySupportTickets: z.array(z.object({ id: z.string(), kind: z.string(), status: z.string(), message: z.string() }).passthrough()),
  listAdminSupportTickets: z.array(z.object({ id: z.string(), kind: z.string(), status: z.string(), ownerUserId: z.string() }).passthrough()),
  listAdminErrorReports: z.array(z.object({ id: z.string(), created_at: z.string(), mistake: z.string(), status: z.string() }).passthrough()),
  adminReanalyze: z.record(z.string(), z.string()),
  getAdminAccuracy: z.object({
    runs: z.array(z.object({ created_at: z.string(), git_sha: z.string(), cases: z.number(), passed: z.boolean(), scores: z.record(z.string(), z.unknown()) })),
    ratings: z.array(z.object({ day: z.string(), rating: z.enum(["correct", "minor_error", "major_error"]), count: z.number() })),
  }),
  listAdminRegistries: z.record(
    z.string(),
    z.array(z.object({ key: z.string(), name: z.string(), group: z.string(), status: z.enum(["draft", "approved"]), text: z.string(), watch: z.string() }).passthrough()),
  ),
  getAdminSampleQueue: z.array(z.object({ run_id: z.string(), created_at: z.string(), in_short: z.array(z.string()) }).passthrough()),
  rateAdminSample: z.object({ id: z.string() }),
  listAdminSampleRatings: z.array(z.object({ id: z.string(), created_at: z.string(), run_id: z.string(), rating: z.string(), status: z.string() }).passthrough()),
  getAdminFullAnalysis: z.object({ run_id: z.string(), artifacts: z.array(z.object({ kind: z.string(), key: z.string(), status: z.string(), payload: z.record(z.string(), z.unknown()) })) }),
  getQuestions: z.array(QuestionSchema).nullable(),
  updateQuestion: QuestionSchema,
  getTrace: TraceSchema.nullable(),
  getSecondOpinion: SecondOpinionStateSchema,
  submitSecondOpinion: SecondOpinionStateSchema,
  getComparison: ComparisonSchema.nullable(),
  createShareLink: CreatedShareLinkSchema,
  listShareLinks: z.array(ShareLinkSummarySchema),
  listShareFeedback: z.array(ShareLinkFeedbackSchema),
  openSharedCase: SharedCaseSchema,
  listSharedCaseFacts: CaseFactsSchema,
  getCaseFactReview: FactReviewSchema,
  checkPartnerCode: CodeCheckedSchema,
  redeemPartnerCode: CodeRedeemedSchema,
  getNearbyPartners: z.array(NearbyPartnerSchema),
  getMyClinics: z.array(ClinicSummarySchema),
  lookupClinic: ClinicLookupSchema,
  getClinicStats: ClinicStatsSchema,
  getClinicBilling: ClinicBillingSchema,
  confirmClinicPlaySubscription: SubscriptionStatusSchema,
  getClinicInbox: z.array(InboxItemSchema),
  openClinicInboxCase: SharedCaseSchema,
  requestAppointment: z.string().min(1),
  applyToRegisterClinic: z.string().min(1),
  adminListClinicApplications: z.array(AdminApplicationSchema),
  adminDecideClinicApplication: z.string().nullable(),
  adminListPartners: z.array(AdminPartnerSchema),
  getMyAppointments: z.array(AppointmentSchema),
  getClinicAppointments: z.array(ClinicAppointmentSchema),
  getClinicSchedule: ClinicScheduleSchema,
  getClinicOpenSlots: z.array(OpenDaySchema),
  getMyClinicApplication: ClinicApplicationSchema.nullable(),
};

/** Parse a value against a method's schema, or throw a `ContractError`. */
export function validateResponse<T>(method: string, schema: z.ZodType<T>, value: unknown): T {
  const result = schema.safeParse(value);
  if (!result.success) throw new ContractError(method, z.prettifyError(result.error));
  return result.data;
}

/** Wrap any `AdvisorApi` so every response is validated before it is returned. */
export function withValidation(base: AdvisorApi): AdvisorApi {
  return new Proxy(base, {
    get(target, prop: string) {
      const key = prop as keyof AdvisorApi;
      const value = target[key];
      const schema = RESPONSE_SCHEMAS[key];
      if (typeof value !== "function" || !schema) return value;
      return async (...args: unknown[]) => {
        const raw = await (value as (...a: unknown[]) => Promise<unknown>).apply(target, args);
        return validateResponse(key, schema, raw);
      };
    },
  });
}
