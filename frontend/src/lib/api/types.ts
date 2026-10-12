import type { CaseReport } from "@/domain/case-report";
import type {
  AnalysisRun,
  CaseOverview,
  CaseSummary,
  Comparison,
  CrossReviewData,
  DocumentItem,
  EvidenceData,
  NewCaseInput,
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
export interface AdvisorApi {
  listCases(): Promise<CaseSummary[]>;
  getCase(caseId: string): Promise<CaseSummary | null>;
  getCaseOverview(caseId: string): Promise<CaseOverview | null>;
  createCase(input: NewCaseInput): Promise<CaseSummary>;
  /** PATCH /cases/{id}: changes only the visible name; the id, code, links and documents are untouched. */
  renameCase(caseId: string, title: string): Promise<CaseSummary>;
  deleteCase(caseId: string): Promise<void>;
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
}
