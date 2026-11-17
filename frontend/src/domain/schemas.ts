import { z } from "zod";

/**
 * Rohini AI contracts: the single source of truth.
 *
 * Every shape the frontend consumes from "the backend" is declared here once,
 * as a Zod schema. The TypeScript types in `types.ts` are INFERRED from these
 * schemas, so a type and its runtime validator can never drift apart. The API
 * layer (`src/lib/api/validate.ts`) parses every response with these schemas,
 * which rejects malformed mock or backend data before it reaches the UI.
 *
 * Versioned contracts carry an explicit `schema_version`:
 *   case.v1 · specialist_report.v1 · report.v2 · trace.v1 · run.v1
 *
 * Naming note: this file is the FRONTEND DOMAIN model. It mixes snake_case
 * (`schema_version`, `run_id`, `missing_info`, ...) and the camelCase names the
 * Phase 1 UI already used (`factRefs`, `routingReason`, ...). The WIRE contract
 * is snake_case throughout (ADR 0001, docs/adr/0001-wire-casing.md): the explicit
 * adapter in `src/lib/api/http/casing.ts` converts at the API boundary, and the
 * backend's Pydantic models in `backend/app/schemas/` mirror the wire form.
 */

export const SCHEMA_VERSIONS = {
  case: "case.v1",
  specialistReport: "specialist_report.v1",
  report: "report.v2",
  trace: "trace.v1",
  run: "run.v1",
} as const;

// ── Primitives ───────────────────────────────────────────
const Id = z.string().min(1);
const IsoDate = z.string().regex(/^\d{4}-\d{2}-\d{2}/, "expected an ISO date");

export const FactKindSchema = z.enum(["patient_fact", "interpretation", "external_evidence"]);
export const ContentKindSchema = z.enum(["patient_fact", "interpretation", "external_evidence", "template"]);
export const FlagSchema = z.enum(["uncertain", "missing", "disagreement"]);
export const ConfidenceSchema = z.enum(["high", "moderate", "low"]);
export const ImportanceSchema = z.enum(["high", "medium", "low"]);
export const SexSchema = z.enum(["F", "M", "X"]);
export const AgeGroupSchema = z.enum(["newborn", "infant", "child", "adolescent", "adult", "older_adult", "unknown"]);
/** Prototype-only sample identifiers. The real backend has no scenarios. */
export const ScenarioIdSchema = z.enum(["cardiology", "missing_info", "conflicting"]);
/** The language a report is written in; chosen when the case starts, changeable in the profile. */
export const ReportLanguageSchema = z.enum(["en", "hi", "hinglish"]);
export const CaseStatusSchema = z.enum(["draft", "awaiting_upload", "processing", "complete", "partial", "failed"]);

// ── Case and documents ───────────────────────────────────
export const CaseSummarySchema = z.object({
  id: Id,
  /** Pseudonymous display code. Full names never appear on case screens. */
  code: Id,
  /** Prototype-only display string. The real backend never sends a label for the owner. */
  ownerLabel: z.string().optional(),
  ageYears: z.number().int().min(0).max(120),
  ageMonths: z.number().int().min(0).max(11).optional(),
  ageGroup: AgeGroupSchema.optional(),
  sex: SexSchema,
  concern: z.string(),
  proposedTreatment: z.string().optional(),
  status: CaseStatusSchema,
  /** Prototype-only. Absent from real backend responses. */
  scenario: ScenarioIdSchema.optional(),
  documentCount: z.number().int().min(0),
  updatedAt: IsoDate,
  runId: Id.optional(),
  /** Prototype-only. Specialty routing is part of the AI phase, so the real backend does not send it yet. */
  specialtyLabel: z.string().optional(),
  /** Short patient-facing name for lists ("Knee pain"). */
  title: z.string().optional(),
  /** Who the case is about (absent on a case made before family members existed). */
  personId: Id.optional(),
  personName: z.string().optional(),
  personRelation: z.enum(["self", "parent", "spouse", "child", "sibling", "other"]).optional(),
  pregnancyStatus: z.enum(["pregnant", "not_pregnant", "unknown"]).optional(),
  reportLanguage: ReportLanguageSchema.optional(),
});

export const DocumentTypeSchema = z.enum(["lab", "ecg", "prescription", "discharge", "imaging", "consult", "other"]);
export const DocumentStatusSchema = z.enum(["ready", "processing", "partially_read", "needs_attention", "failed", "duplicate"]);

export const EvidenceGeometrySchema = z.object({
  x: z.number().min(0), y: z.number().min(0), width: z.number().positive(), height: z.number().positive(),
  polygon: z.array(z.tuple([z.number(), z.number()])).optional(),
});
export const PrescriptionEvidenceSchema = z.object({
  schemaVersion: z.literal("prescription-evidence.v1"), documentId: Id, sourceDocumentRef: z.string().min(1),
  coordinateSystem: z.enum(["normalized_0_1", "pixel"]), generatedBy: z.string().min(1), detectorAvailable: z.boolean(),
  pages: z.array(z.object({
    page: z.number().int().min(1), width: z.number().int().positive(), height: z.number().int().positive(), coordinateSystem: z.enum(["normalized_0_1", "pixel"]),
    sourceImageRef: z.string().min(1), printedOcr: z.array(z.object({ id: Id, text: z.string().min(1), geometry: EvidenceGeometrySchema, confidence: z.number().min(0).max(1).nullable().optional(), sourceRef: z.string().min(1) })),
    annotations: z.array(z.object({ id: Id, type: z.enum(["tick_check", "cross", "circle", "underline", "strike_through", "arrow", "handwritten_correction", "checkbox", "unknown"]), geometry: EvidenceGeometrySchema, detector: z.string().min(1), detectorVersion: z.string().min(1), confidence: z.number().min(0).max(1).nullable().optional(), uncertain: z.boolean(), associationState: z.enum(["assigned", "ambiguous", "unassigned"]), medicationRowId: Id.optional(), evidenceRefs: z.array(Id) })),
  })),
});

/** The review of printed prescription lines and marks seen on the page (contract prescription-evidence.v1). */
export const EvidenceReviewStatusSchema = z.enum(["unreviewed", "confirmed", "corrected", "rejected"]);
export const EvidenceClaritySchema = z.enum(["clear", "not_fully_clear", "could_not_be_read"]);
export const EvidenceStateSchema = z.enum(["ok", "not_present", "unreadable", "detector_unavailable", "low_confidence"]);
export const EvidenceBoxSchema = z.object({ x: z.number().min(0), y: z.number().min(0), width: z.number().positive(), height: z.number().positive() });
export const EvidenceReviewStateSchema = z.object({
  status: EvidenceReviewStatusSchema,
  version: z.number().int().min(0),
  corrected: z.record(z.string(), z.unknown()).optional(),
});
export const EvidenceLineSchema = z.object({
  id: Id, text: z.string(), box: EvidenceBoxSchema, clarity: EvidenceClaritySchema, review: EvidenceReviewStateSchema, markIds: z.array(Id),
});
export const EvidenceMarkSchema = z.object({
  id: Id, markType: z.string(), box: EvidenceBoxSchema, clarity: EvidenceClaritySchema, detector: z.string(), detectorVersion: z.string(),
  lineId: Id.optional(), association: z.enum(["assigned", "ambiguous", "unassigned"]), review: EvidenceReviewStateSchema,
});
export const EvidenceDocumentSchema = z.object({
  documentId: Id, state: EvidenceStateSchema, detectorAvailable: z.boolean(), reasonCode: z.string().optional(),
  pages: z.array(z.object({ page: z.number().int().min(1), width: z.number().int().positive(), height: z.number().int().positive(), lines: z.array(EvidenceLineSchema), marks: z.array(EvidenceMarkSchema) })),
  notes: z.array(z.object({ kind: z.literal("ask_doctor_about_marked_line"), annotationId: Id, page: z.number().int().min(1), text: z.string() })),
});
export const EvidenceReviewDataSchema = z.object({
  schemaVersion: z.literal("prescription-evidence.v1"), caseId: Id, runId: Id.optional(), state: EvidenceStateSchema, documents: z.array(EvidenceDocumentSchema),
});
export const EvidenceReviewResultSchema = z.object({ itemId: Id, itemKind: z.enum(["mark", "line"]), review: EvidenceReviewStateSchema });

export const DocumentItemSchema = z.object({
  id: Id,
  name: z.string().min(1),
  type: DocumentTypeSchema,
  /** Unknown for a file that could not be read (needs_attention or failed). */
  pages: z.number().int().min(1).optional(),
  sizeKb: z.number().min(0),
  status: DocumentStatusSchema,
  uploadedAt: IsoDate,
  ocrConfidence: z.number().min(0).max(1).optional(),
  note: z.string().optional(),
});

export const SourceRefSchema = z.object({
  docId: Id,
  page: z.number().int().min(1),
  section: z.string().optional(),
  snippet: z.string().min(1),
});

export const FactSchema = z.object({
  id: Id,
  type: z.enum([
    "symptom",
    "lab_result",
    "ecg",
    "procedure_finding",
    "medication",
    "diagnosis",
    "recommendation",
    "treatment_history",
    "imaging",
  ]),
  label: z.string(),
  value: z.string().optional(),
  flag: z.enum(["high", "low", "abnormal"]).optional(),
  date: IsoDate,
  source: SourceRefSchema,
  confidence: z.number().min(0).max(1),
  uncertainValue: z.boolean().optional(),
});

export const TimelineEventSchema = z.object({
  id: Id,
  date: IsoDate,
  precision: z.enum(["day", "month", "approx"]),
  title: z.string(),
  detail: z.string(),
  factId: Id,
  conflict: z.string().optional(),
});

export const TimelineGapSchema = z.object({ id: Id, afterEventId: Id, text: z.string() });

export const TimelineDataSchema = z.object({
  events: z.array(TimelineEventSchema),
  gaps: z.array(TimelineGapSchema),
  checks: z.array(z.string()),
});

// ── Specialists: specialist_report.v1 ────────────────────
/**
 * Any registered specialty, sub-specialty or capability. The registry (backend `registry/agents.yaml`) is the
 * list of ids; the wire type is an identifier so adding a specialist never changes this contract (ADR 0012).
 */
export const SpecialistIdSchema = z.string().regex(/^[a-z][a-z0-9_]{2,63}$/);

export const FindingSchema = z.object({
  id: Id,
  statement: z.string().min(1),
  kind: FactKindSchema,
  importance: ImportanceSchema,
  factRefs: z.array(Id),
  sourceIds: z.array(Id).optional(),
});

export const UncertaintySchema = z.object({
  id: Id,
  text: z.string().min(1),
  impact: ImportanceSchema,
  resolvableBy: z.string().optional(),
});

export const MissingInfoSchema = z.object({ id: Id, item: z.string().min(1), whyItMatters: z.string() });

export const SpecialistQuestionSchema = z.object({
  id: Id,
  text: z.string().min(1),
  priority: z.union([z.literal(1), z.literal(2), z.literal(3)]),
  /** Finding / uncertainty / missing-info IDs that triggered the question. */
  linkedTo: z.array(Id),
});

export const EvidenceRefSchema = z.object({ sourceId: Id, title: z.string(), section: z.string() });

export const SpecialistReportSchema = z.object({
  schema_version: z.literal(SCHEMA_VERSIONS.specialistReport),
  id: Id,
  run_id: Id,
  case_id: Id,
  /** Specialty identity */
  specialist: SpecialistIdSchema,
  name: z.string().min(1),
  version: z.string().min(1),
  tier: z.union([z.literal(1), z.literal(2), z.literal(3)]),
  priority: z.enum(["mandatory", "optional"]),
  routingReason: z.string(),
  status: z.enum(["complete", "incomplete", "failed"]),
  statusNote: z.string().optional(),
  confidence: z.object({ overall: ConfidenceSchema, reason: z.string() }),
  findings: z.array(FindingSchema),
  uncertainties: z.array(UncertaintySchema),
  missing_info: z.array(MissingInfoSchema),
  contradictions: z.array(z.object({ id: Id, description: z.string(), between: z.array(Id) })),
  considerations: z.array(FindingSchema),
  questions: z.array(SpecialistQuestionSchema),
  evidence_refs: z.array(EvidenceRefSchema),
  limitations: z.array(z.string()),
  /** Specialty-specific additions, e.g. { cardiology: { risk_scores_mentioned: [] } } */
  extensions: z.record(z.string(), z.unknown()).optional(),
});

export const RoutingPlanSchema = z.object({
  selected: z.array(z.object({ specialist: SpecialistIdSchema, priority: z.enum(["mandatory", "optional"]), reason: z.string() })),
  notSelected: z.array(z.object({ name: z.string(), why: z.string() })),
  missingForRouting: z.array(z.string()),
});

export const PerspectivesDataSchema = z.object({
  routing: RoutingPlanSchema,
  reports: z.array(SpecialistReportSchema),
});

// ── Cross review ─────────────────────────────────────────
export const CellStanceSchema = z.enum(["supports", "needs_context", "differs", "flags_issue", "not_assessed"]);
export const RelationshipSchema = z.enum([
  "agreement",
  "partial",
  "disagreement",
  "missing_info",
  "medication_conflict",
  "additional_context",
]);

export const MatrixRowSchema = z.object({
  id: Id,
  topic: z.string(),
  cells: z.partialRecord(SpecialistIdSchema, CellStanceSchema),
  relationship: RelationshipSchema,
  summary: z.string(),
  perspectives: z.array(z.object({ specialist: SpecialistIdSchema, reasoning: z.string() })),
  itemIds: z.array(Id),
});

export const CrossReviewDataSchema = z.object({
  specialists: z.array(z.object({ id: SpecialistIdSchema, name: z.string() })),
  rows: z.array(MatrixRowSchema),
});

// ── Evidence and verification ────────────────────────────
export const VerificationStatusSchema = z.enum([
  "supported",
  "partially_supported",
  "unclear",
  "contradicted",
  "insufficient_evidence",
]);

export const ExternalSourceSchema = z.object({
  id: Id,
  title: z.string(),
  publisher: z.string(),
  year: z.number().int(),
  licence: z.string(),
  section: z.string(),
  snippet: z.string(),
});

export const ClaimSchema = z.object({
  id: Id,
  text: z.string().min(1),
  kind: FactKindSchema,
  agent: SpecialistIdSchema,
  status: VerificationStatusSchema,
  rationale: z.string(),
  patientFactIds: z.array(Id),
  externalSourceIds: z.array(Id),
  /** Removed claims stay visible so people can see what was filtered out. */
  removed: z.boolean().optional(),
  removalReason: z.string().optional(),
});

export const EvidenceDataSchema = z.object({ claims: z.array(ClaimSchema), sources: z.array(ExternalSourceSchema) });

// ── Synthesis ────────────────────────────────────────────
export const SynthesisItemSchema = z.object({
  id: Id,
  text: z.string().min(1),
  kind: FactKindSchema,
  group: z.enum([
    "fact",
    "interpretation",
    "agreement",
    "disagreement",
    "missing",
    "uncertainty",
    "clarification",
    "medication",
    "proposal",
  ]),
  confidence: ConfidenceSchema,
  flag: FlagSchema.optional(),
  derivedFrom: z.array(Id).min(1),
  impact: ImportanceSchema.optional(),
});

export const SynthesisSchema = z.object({
  id: Id,
  /** The reviewer is an AI, never a human doctor. The UI always says so. */
  reviewer: z.object({
    label: z.string(),
    tier: z.union([z.literal(2), z.literal(3)]),
    escalated: z.boolean(),
    escalationReason: z.string().optional(),
  }),
  items: z.array(SynthesisItemSchema),
  rubric: z.array(z.object({ factor: z.string(), weight: z.string() })),
});

// ── Report: report.v2 (twelve sections, the patient's journey) ──
export const ReportSectionTypeSchema = z.enum([
  "bullets",
  "medicines",
  "tests",
  "missing",
  "specialists",
  "priorities",
  "questions",
  "references",
  "disclaimer",
]);

export const QuestionAudienceSchema = z.enum(["current_doctor", "second_opinion_doctor"]);
export const QuestionStatusSchema = z.enum(["not_asked", "partially_answered", "answered"]);

export const ReportItemSchema = z
  .object({
    /** Stable ID used for traceability. Only fixed template text has none. */
    id: Id.optional(),
    text: z.string().min(1),
    kind: ContentKindSchema,
    flag: FlagSchema.optional(),
    evidenceIds: z.array(Id),
    meta: z.record(z.string(), z.string()).optional(),
  })
  .refine((i) => i.kind === "template" || (!!i.id && i.evidenceIds.length > 0), {
    message: "every non-template report item needs an id and at least one evidence ID",
  });

export const ReportSectionSchema = z.object({
  /** 1..12, fixed. */
  number: z.number().int().min(1).max(12),
  type: ReportSectionTypeSchema,
  items: z.array(ReportItemSchema),
  questionAudience: QuestionAudienceSchema.optional(),
});

export const PatientReportSchema = z
  .object({
    schema_version: z.literal(SCHEMA_VERSIONS.report),
    id: Id,
    caseId: Id,
    runId: Id,
    generatedAt: IsoDate,
    sections: z.array(ReportSectionSchema),
    // "needs_review": the report did not meet the readability requirement; it must be shown as such.
    review_status: z.enum(["ready", "needs_review"]).optional(),
    review_reasons: z.array(z.string().regex(/^[a-z][a-z0-9_]{0,63}$/)).optional(),
  })
  .refine((r) => r.sections.length === 12 && r.sections.every((s, i) => s.number === i + 1), {
    message: "a report has exactly the 12 blueprint sections, numbered 1..12 in order",
    path: ["sections"],
  });

// ── Questions ────────────────────────────────────────────
export const QuestionSchema = z.object({
  id: Id,
  audience: QuestionAudienceSchema,
  priority: z.union([z.literal(1), z.literal(2), z.literal(3)]),
  category: z.string(),
  text: z.string().min(1),
  /** Why this question was generated for this person. */
  trigger: z.string(),
  linkedItemIds: z.array(Id).min(1),
  status: QuestionStatusSchema,
  note: z.string().optional(),
});

// ── Analysis run: run.v1 ─────────────────────────────────
export const StepStatusSchema = z.enum(["pending", "running", "done", "warning", "failed", "skipped"]);
export const RunStatusSchema = z.enum(["running", "complete", "partial", "failed"]);
export const RunOutcomeSchema = z.enum(["complete", "partial", "failed"]);

export const RunStepSchema = z.object({
  /** 1..N in workflow order (case_analysis has 14), title from i18n key run.s{n} */
  n: z.number().int().min(1).max(64),
  status: StepStatusSchema,
  note: z.string().optional(),
});

export const AnalysisRunSchema = z
  .object({
    schema_version: z.literal(SCHEMA_VERSIONS.run),
    id: Id,
    caseId: Id,
    status: RunStatusSchema,
    progress: z.number().min(0).max(1),
    steps: z.array(RunStepSchema),
    startedAt: IsoDate,
    finishedAt: IsoDate.optional(),
    /** Present when a critical failure stops the run. */
    failure: z.object({ title: z.string(), body: z.string() }).optional(),
    /** Present when the run finished with gaps. */
    warnings: z.array(z.string()),
  })
  .refine((r) => r.steps.length >= 1 && r.steps.every((s, i) => s.n === i + 1), {
    message: "a run has at least one step, numbered 1..N in order",
    path: ["steps"],
  })
  .refine((r) => r.status !== "failed" || !!r.failure, {
    message: "a failed run must explain itself in `failure`",
    path: ["failure"],
  });

// ── Second opinion ───────────────────────────────────────
export const ComparisonRelationshipSchema = z.enum(["agreement", "differs", "new_info", "changed", "unresolved"]);

export const ComparisonRowSchema = z.object({
  id: Id,
  topic: z.string(),
  opinionA: z.string(),
  opinionB: z.string(),
  evidenceA: z.array(Id),
  evidenceB: z.array(Id),
  relationship: ComparisonRelationshipSchema,
  itemIds: z.array(Id),
});

export const SecondOpinionStateSchema = z.object({
  status: z.enum(["none", "processing", "ready"]),
  documentName: z.string().optional(),
});

export const ComparisonSchema = z.object({
  opinionALabel: z.string(),
  opinionBLabel: z.string(),
  rows: z.array(ComparisonRowSchema),
  nextQuestions: z.array(z.object({ audience: z.string(), text: z.string(), itemIds: z.array(Id) })),
  /** Question IDs the second opinion appears to address. */
  answeredByOpinion: z.array(z.object({ questionId: Id, note: z.string(), status: QuestionStatusSchema })),
});

// ── Trace: trace.v1 ──────────────────────────────────────
export const TraceLevelSchema = z.enum([
  "report",
  "synthesis",
  "specialist",
  "verification",
  "evidence_source",
  "fact",
  "timeline",
  "matrix",
  "question",
  "comparison",
]);

export const TraceNodeSchema = z.object({
  id: Id,
  level: TraceLevelSchema,
  text: z.string(),
  kind: ContentKindSchema.optional(),
  flag: FlagSchema.optional(),
  status: VerificationStatusSchema.optional(),
  /** Free-form label, e.g. "Cardiology perspective". */
  label: z.string().optional(),
  source: SourceRefSchema.optional(),
  externalSource: ExternalSourceSchema.optional(),
  get children() {
    return z.array(TraceNodeSchema);
  },
});

export const TraceSchema = z.object({
  schema_version: z.literal(SCHEMA_VERSIONS.trace),
  itemId: Id,
  root: TraceNodeSchema,
});

// ── Canonical case: case.v1 ──────────────────────────────
const FactItem = z.object({ text: z.string(), fact_ref: Id });
const TestItem = z.object({
  name: z.string(),
  value: z.string().optional(),
  flag: z.string().optional(),
  /** Only when the document states a readable date: an undated result is still a result. */
  date: IsoDate.optional(),
  fact_ref: Id,
  // Only what the document states; an unstated field is absent, never inferred.
  unit: z.string().optional(),
  reference_range: z.string().optional(),
  modality: z.string().optional(),
  body_region: z.string().optional(),
  impression: z.string().optional(),
  specimen: z.string().optional(),
  diagnosis: z.string().optional(),
});

/**
 * The canonical structured case the backend stores and hands to agents
 * (blueprint: "Structured patient case"). Identity fields (names, phone, email,
 * hospital IDs) are never part of it: agents see pseudonymous slices only.
 */
export const CaseV1Schema = z.object({
  schema_version: z.literal(SCHEMA_VERSIONS.case),
  case_id: Id,
  demographics: z.object({ age: z.number().int().min(0).max(120), sex: SexSchema }),
  chief_concern: z.string(),
  symptoms: z.array(z.object({ text: z.string(), onset: z.string().optional(), fact_ref: Id })),
  diagnoses: z.array(z.object({ name: z.string(), status: z.enum(["documented", "suspected"]), fact_ref: Id })),
  history: z.array(FactItem),
  allergies: z.array(FactItem),
  medications: z.array(
    z.object({
      name: z.string(),
      dose: z.string().optional(),
      freq: z.string().optional(),
      start: z.string().optional(),
      fact_ref: Id,
      // Only what the document states. `indication` is the documented purpose, never an inferred one.
      route: z.string().optional(),
      duration: z.string().optional(),
      stop: z.string().optional(),
      indication: z.string().optional(),
      status: z.enum(["active", "stopped", "held", "not_documented"]).optional(),
    }),
  ),
  investigations: z.object({
    labs: z.array(TestItem),
    imaging: z.array(TestItem),
    ecg: z.array(TestItem),
    pathology: z.array(TestItem),
  }),
  procedures: z.array(FactItem),
  surgeries: z.array(FactItem),
  treatment_history: z.array(FactItem),
  recommendations: z.array(z.object({ by: z.string(), text: z.string(), fact_ref: Id })),
  proposed: z.object({ treatment: z.array(z.string()), procedure: z.array(z.string()) }),
  timeline_ref: Id,
  unresolved_questions: z.array(z.string()),
  missing_information: z.array(z.object({ item: z.string(), why_matters: z.string() })),
  evidence_refs: z.array(Id),
  extensions: z.record(z.string(), z.unknown()),
});

// ── Aggregates returned per case ─────────────────────────
export const CaseOverviewSchema = z.object({
  summary: CaseSummarySchema,
  documents: z.array(DocumentItemSchema),
  /** Quick highlights shown on the overview; each links to a trace. */
  highlights: z.array(z.object({ id: Id, text: z.string(), flag: FlagSchema.optional() })),
  analysisAvailable: z.boolean(),
});

export const SafetyCheckResultSchema = z.object({
  redFlag: z.boolean(),
  matched: z.array(z.string()),
  category: z.enum(["cardiac", "stroke", "breathing", "bleeding", "self_harm"]).optional(),
});

// ── Ask about your case ──────────────────────────────────
export const ChatKindSchema = z.enum(["question", "answer", "not_in_case", "declined", "urgent", "limit", "unavailable"]);
export const ChatMessageSchema = z.object({
  id: Id,
  role: z.enum(["user", "assistant"]),
  kind: ChatKindSchema,
  text: z.string().min(1),
  createdAt: z.string(),
  language: ReportLanguageSchema,
  /** The report section an answer came from. */
  section: z.string().optional(),
  /** General background an answer used (draft reference text), by title. */
  sources: z.array(z.object({ id: z.string(), title: z.string() })),
});
export const ChatHistorySchema = z.object({
  messages: z.array(ChatMessageSchema),
  /** How many more questions this case allows, and the allowance itself. */
  remaining: z.number().int().min(0),
  limit: z.number().int().min(1),
});

// ── Family members ───────────────────────────────────────
export const RelationSchema = z.enum(["self", "parent", "spouse", "child", "sibling", "other"]);
export const OtherRelationSchema = z.enum(["parent", "spouse", "child", "sibling", "other"]);
export const PregnancySchema = z.enum(["pregnant", "not_pregnant", "unknown"]);

export const PersonSchema = z.object({
  id: Id,
  displayName: z.string().min(1).max(40),
  relation: RelationSchema,
  isSelf: z.boolean(),
  createdAt: IsoDate,
  sex: SexSchema.optional(),
  dateOfBirth: z.string().optional(),
  ageYears: z.number().int().min(0).max(120).optional(),
  ageMonths: z.number().int().min(0).max(11).optional(),
  pregnancyStatus: PregnancySchema.optional(),
  consentBasis: z.enum(["permission", "guardian"]).optional(),
  consentedAt: z.string().optional(),
});

export const PeopleListSchema = z.object({
  people: z.array(PersonSchema),
  maxOthers: z.number().int().min(0),
  slotsLeft: z.number().int().min(0),
});

/** One lab value measured on several dates across a person's reports (GET /people/{id}/trends). */
export const TrendSeriesSchema = z.object({
  name: z.string().min(1),
  unit: z.string().optional(),
  range: z.object({ low: z.number().optional(), high: z.number().optional() }).optional(),
  points: z.array(z.object({ date: z.string().regex(/^\d{4}-\d{2}-\d{2}$/), value: z.number(), status: z.enum(["normal", "low", "high", "no_range", "not_classifiable"]), caseId: z.string().min(1) })).min(2),
  change: z.object({ absolute: z.number(), percent: z.number().optional() }),
  versusPrintedRange: z.enum(["inside", "closer", "further", "same"]).optional(),
  summary: z.string().min(1),
});

const BookDate = z.string().regex(/^\d{4}-\d{2}-\d{2}$/);

/** GET /people/{id}/health-book: what all of one person's finished reports say, in one place. Results only. */
export const HealthBookSchema = z.object({
  reportsUsed: z.number().int().min(0),
  since: BookDate.optional(),
  trends: z.array(TrendSeriesSchema),
  history: z.array(z.object({ date: BookDate, label: z.string().min(1), kind: z.enum(["event", "imaging", "test", "medicine", "symptom"]), caseId: z.string().min(1) })),
  /** A medicine as a record wrote it; `seenOn` is the report's date, not a claim that it is taken now. */
  medicines: z.array(z.object({ name: z.string().min(1), caseId: z.string().min(1), seenOn: BookDate, frequency: z.string().optional() })),
  pendingTests: z.array(z.object({ text: z.string().min(1), caseId: z.string().min(1) })),
  toAsk: z.array(z.object({ caseId: z.string().min(1), title: z.string().min(1), open: z.number().int().min(1), total: z.number().int().min(1) })),
  /** Records worth asking a hospital or lab for, across every case (never advice). */
  toCollect: z.array(z.object({ text: z.string().min(1), kind: z.enum(["result", "prescription", "images", "report"]), caseId: z.string().min(1) })),
});

/** What the form collects to add someone: the date of birth OR an age, and the tick. */
export const NewPersonInputSchema = z.object({
  displayName: z.string().trim().min(1).max(40),
  relation: OtherRelationSchema,
  sex: SexSchema,
  dateOfBirth: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
  ageYears: z.number().int().min(0).max(120).optional(),
  ageMonths: z.number().int().min(0).max(11).optional(),
  pregnancyStatus: PregnancySchema.optional(),
  /** The ticked words ("I have this person's permission ..."): their version is stored with the time. */
  consentVersion: z.string().min(1),
});

export const PersonPatchSchema = z.object({
  displayName: z.string().trim().min(1).max(40).optional(),
  sex: SexSchema.optional(),
  dateOfBirth: z.string().regex(/^\d{4}-\d{2}-\d{2}$/).optional(),
  ageYears: z.number().int().min(0).max(120).optional(),
  ageMonths: z.number().int().min(0).max(11).optional(),
  pregnancyStatus: PregnancySchema.optional(),
});

export const NewCaseInputSchema = z.object({
  /** The person the case is for. The server takes age, sex and pregnancy status from them. */
  personId: Id.optional(),
  /** What the person wants help with ("Understanding my treatment"). */
  intent: z.string().optional(),
  concern: z.string().min(1),
  proposedTreatment: z.string().optional(),
  ageYears: z.number().int().min(0).max(120),
  ageMonths: z.number().int().min(0).max(11).optional(),
  ageGroup: AgeGroupSchema.optional(),
  sex: SexSchema,
  reportLanguage: ReportLanguageSchema.optional(),
  /** Prototype-only. */
  scenario: ScenarioIdSchema.optional(),
});

export const StartAnalysisResultSchema = z.object({ runId: Id });

// ── API error envelope (backend ADR 0002) ────────────────
/**
 * Every /api/v1 error response. This is a WIRE shape (snake_case), validated before it is turned
 * into an `ApiError`. `code` is a plain string so a code added by a newer backend still parses.
 */
export const ErrorEnvelopeSchema = z.object({
  error: z.object({
    code: z.string().min(1),
    message: z.string(),
    request_id: z.string().min(1),
    details: z.record(z.string(), z.unknown()).default({}),
  }),
});

/** The currencies reports are sold in. */
export const CreditCurrencySchema = z.enum(["INR", "USD"]);

/**
 * One plan on sale: how many reports (`credits` in code) and its own fixed price in each currency, in minor units (paise,
 * cents). Prices come from the server (credit_settings), never from the app, and are never converted by a rate.
 */
export const CreditPackSchema = z.object({
  id: z.string().min(1),
  credits: z.number().int().min(1),
  label: z.string().min(1),
  prices: z.object({ INR: z.number().int().min(1), USD: z.number().int().min(1) }),
});

/**
 * The caller's credits: one pays for one analysis. `recent` is the last few ledger lines, newest first. `balance` is
 * never negative (after a refund of spent credits the account may owe some; the person sees 0). `packs` is empty when
 * buying is off.
 */
export const CreditsSummarySchema = z.object({
  balance: z.number().int().min(0),
  canBuy: z.boolean(),
  packs: z.array(CreditPackSchema),
  /** Present only when Google Play Billing is on: which Play product sells which plan, and the obfuscated account id. */
  play: z
    .object({
      accountId: z.string().min(1),
      products: z.array(z.object({ packId: z.string(), productId: z.string(), credits: z.number().int().min(1) })),
    })
    .optional(),
  recent: z.array(
    z.object({
      delta: z.number().int(),
      reason: z.enum(["signup", "purchase", "analysis", "refund", "admin_grant", "admin_adjust"]),
      createdAt: z.string(),
    }),
  ),
});

/** What Razorpay Checkout needs in the browser (the key id is public; the secret never leaves the server). */
export const CreditOrderSchema = z.object({
  orderId: z.string().min(1),
  keyId: z.string().min(1),
  amountMinor: z.number().int().min(1),
  currency: CreditCurrencySchema,
  quantity: z.number().int().min(1),
});

export const CreditPaymentProofSchema = z.object({
  razorpayOrderId: z.string().min(1),
  razorpayPaymentId: z.string().min(1),
  razorpaySignature: z.string().min(1),
});

/** What the server says after a Google Play purchase was sent to it. */
export const PlayConfirmedSchema = z.object({
  status: z.enum(["credited", "already_credited", "pending", "cancelled"]),
  balance: z.number().int().min(0),
  added: z.number().int().min(0),
  consumed: z.boolean(),
});

export const CreditPaidSchema = z.object({ balance: z.number().int().min(0), added: z.number().int().min(0) });
