import { z } from "zod";

/**
 * `case_report.v3`: the JSON the case-report page is generated from. Every claim is an item that carries the ids of
 * the entities it rests on (`evidence`), looked up in `evidence_map`. Text a rule wrote comes in four registers;
 * `translated: false` means the English is repeated and the page says so.
 *
 * There is deliberately no file or export field in this contract: the PDF is made by the browser from the same document
 * (the print page), and every download is logged by the server.
 */
export const LANGS = ["en", "hi", "hinglish"] as const;
export type Lang = (typeof LANGS)[number];
export type ReadingLevel = "detailed" | "simple";

export const Text4Schema = z.object({
  en: z.string(),
  simple: z.string(),
  hi: z.string(),
  hinglish: z.string(),
  translated: z.boolean().optional(),
});
export type Text4 = z.infer<typeof Text4Schema>;

export const BadgeSchema = z.enum(["ai_observation", "user_reported", "uncertain"]).nullable();
export type Badge = z.infer<typeof BadgeSchema>;

export const CaseItemSchema = z
  .object({
    text: Text4Schema,
    evidence: z.array(z.string()),
    badge: BadgeSchema,
  })
  .passthrough();
export type CaseItem = z.infer<typeof CaseItemSchema>;

export const VizTypeSchema = z.enum([
  "range_bullets",
  "trend_line",
  "swimlane_timeline",
  "med_gantt",
  "symptom_line",
  "body_map",
  "image_viewer",
  "compare_slider",
  "conflict_cards",
  "status_checklist",
  "donut",
  "bar_compare",
]);
export type VizType = z.infer<typeof VizTypeSchema>;

export const VizSpecSchema = z.object({
  viz_id: z.string(),
  type: VizTypeSchema,
  title: z.string(),
  takeaway: z.string(),
  series: z.array(z.object({ entity_ids: z.array(z.string()), label: z.string() })),
  reference_band: z.tuple([z.number(), z.number()]).nullable(),
  unit: z.string().nullable(),
  priority: z.number(),
  alt_text: z.string(),
  data: z.record(z.string(), z.unknown()),
  /** Title and takeaway in Hindi / Hinglish, when the report was translated. */
  i18n: z.record(z.string(), z.record(z.string(), z.string())).default({}),
});
export type VizSpec = z.infer<typeof VizSpecSchema>;

export const EvidenceSchema = z.object({
  kind: z.string(),
  source: z.enum(["explicit", "derived", "ai_observed", "user_reported"]),
  doc_id: z.string().nullable(),
  doc_label: z.string().nullable(),
  page: z.number().nullable(),
  bbox: z.array(z.number()).nullable(),
  quote: z.string().nullable(),
  confidence: z.number(),
  extractor: z.string(),
});
export type Evidence = z.infer<typeof EvidenceSchema>;

const QuestionSchema = z.object({
  id: z.string(),
  text: z.string(),
  evidence: z.array(z.string()),
  trigger: z.string(),
  score: z.number(),
  /** The question in the chosen language, when it was translated. */
  i18n: z.record(z.string(), z.string()).default({}),
});
export type CaseQuestion = z.infer<typeof QuestionSchema>;

export const CardSchema = z.object({
  id: z.enum(["problem", "status", "discuss", "tests"]),
  label: Text4Schema,
  value: z.union([z.string(), Text4Schema]).nullable(),
  hint: Text4Schema.nullable(),
  tone: z.enum(["neutral", "attention", "good"]),
  entity_ids: z.array(z.string()),
  /** What the number counts: a count always names its items. */
  items: z.array(z.string()).default([]),
});
export type Card = z.infer<typeof CardSchema>;

/** A symptom Rohini AI found in the records or the person's words, merged into one with the longest known duration. */
export const SymptomItemSchema = z.object({
  text: Text4Schema,
  /** The symptom's plain name alone (no duration), for the short summary line. */
  label: Text4Schema.optional(),
  group: z.string(),
  key: z.string().nullable(),
  days: z.number().nullable(),
  evidence: z.array(z.string()),
  badge: BadgeSchema,
  from: z.enum(["you", "records", "both"]).default("records"),
});
export type SymptomItem = z.infer<typeof SymptomItemSchema>;

export const ConditionItemSchema = z.object({
  text: Text4Schema,
  short: Text4Schema.optional(),
  why: Text4Schema,
  confirm: Text4Schema.nullable(),
  rank: z.number(),
  evidence: z.array(z.string()),
  badge: BadgeSchema,
});
export type ConditionItem = z.infer<typeof ConditionItemSchema>;

export const RedFlagSchema = z.object({ text: Text4Schema, action: Text4Schema, evidence: z.array(z.string()), badge: BadgeSchema });

export const MedicineCardSchema = z.object({
  text: Text4Schema,
  name: z.string(),
  dose: z.string().nullable(),
  form: z.string().nullable(),
  purpose: Text4Schema,
  how: Text4Schema.nullable(),
  ends: Text4Schema.nullable(),
  end_date: z.string().nullable(),
  finished: z.boolean().nullable(),
  side_effects: Text4Schema.nullable(),
  evidence: z.array(z.string()),
  known_purpose: z.boolean(),
  badge: BadgeSchema,
});
export type MedicineCard = z.infer<typeof MedicineCardSchema>;

export const PrescriptionSchema = z.object({
  date: z.string().nullable(),
  vitals: z.array(z.object({ name: z.string(), value: z.string(), level: z.enum(["ok", "watch", "alert"]), word: Text4Schema.nullable(), evidence: z.array(z.string()) })),
  doctor_wrote: z.object({ text: Text4Schema, fits: z.boolean().nullable(), fit_line: Text4Schema.nullable(), evidence: z.array(z.string()) }).nullable(),
  advice: z.array(z.object({ text: Text4Schema, evidence: z.array(z.string()) })),
  follow_up: z.object({ text: Text4Schema, passed: z.boolean().nullable(), date: z.string().nullable(), evidence: z.array(z.string()) }).nullable(),
});
export type Prescription = z.infer<typeof PrescriptionSchema>;

const LineSchema = z.object({ text: Text4Schema, evidence: z.array(z.string()), badge: BadgeSchema, name: z.string().optional(), colour: z.string().optional() });
export type Line = z.infer<typeof LineSchema>;

export const TestCardSchema = z.object({
  name: z.string(),
  value: z.string(),
  range: z.string().nullable(),
  date: z.string().nullable(),
  status: z.string(),
  status_word: Text4Schema,
  colour: z.enum(["green", "amber", "red", "grey"]),
  measures: Text4Schema.nullable(),
  meaning: Text4Schema,
  trend: z.object({ direction: z.enum(["down", "up", "steady"]), points: z.array(z.object({ date: z.string(), value: z.number() })), text: Text4Schema }).nullable().default(null),
  evidence: z.array(z.string()),
});
export type TestCard = z.infer<typeof TestCardSchema>;

export const TestGroupSchema = z.object({
  group: z.string(),
  title: Text4Schema,
  summary: Text4Schema,
  tests: z.array(TestCardSchema),
  together: Text4Schema.nullable(),
  evidence: z.array(z.string()),
  badge: BadgeSchema,
});
export type TestGroup = z.infer<typeof TestGroupSchema>;

const Line = z.object({ id: z.string(), text: z.string() });

export const CaseReportSchema = z
  .object({
    schema_version: z.literal("case_report.v3"),
    /** The language this report was written in. */
    lang: z.enum(["en", "hi", "hinglish"]),
    cards: z.array(CardSchema),
    bullets: z.array(CaseItemSchema),
    case_id: z.string(),
    synthetic: z.boolean(),
    banner: z.string(),
    urgent: z.object({ show: z.boolean(), text: Text4Schema.nullable().optional(), evidence: z.array(z.string()).optional() }),
    authenticity: z.array(CaseItemSchema),
    /** What Rohini AI found, in simple words, before any question: tests, prescription, scans, timeline, what is unknown. */
    understanding: z.array(CaseItemSchema).default([]),
    /** Who to see first and which tests are worth raising with a doctor. */
    next_steps: z.array(CaseItemSchema).default([]),
    /** Short notes to the person (for example: part of a prescription could not be read). */
    notes: z.array(CaseItemSchema).default([]),
    day_of_illness: z
      .object({ day: z.number(), onset: z.string().nullable(), today: z.string(), evidence: z.array(z.string()) })
      .nullable()
      .default(null),
    /** The kind of case (infection, injury, long-term ...): it chooses which sections lead and which are left out. */
    case_types: z.array(z.object({ type: z.string(), label: Text4Schema.or(z.record(z.string(), z.string())) })).default([]),
    profile: z.object({ types: z.array(z.string()), matters_most: z.array(z.string()), question_focus: z.array(z.string()), charts: z.array(z.string()) }).partial().default({}),
    /** The simple view's sections, in order, for this kind of case. */
    default_sections: z.array(z.string()).default([]),
    in_short: z.array(CaseItemSchema).default([]),
    symptoms: z.array(SymptomItemSchema).default([]),
    symptom_groups: z.array(z.object({ id: z.string(), title: Text4Schema })).default([]),
    red_flags: z.array(RedFlagSchema).default([]),
    conditions: z.array(ConditionItemSchema).default([]),
    conditions_note: Text4Schema.nullable().default(null),
    prescription: PrescriptionSchema.nullable().default(null),
    /** The short default view: one line per medicine, the course status once, only the results that need attention. */
    rx_lines: z.array(LineSchema).default([]),
    rx_status: Text4Schema.nullable().default(null),
    tests_short: z.object({ attention: z.array(LineSchema), normal_line: Text4Schema.nullable(), other_reports: z.array(LineSchema) }).default({ attention: [], normal_line: null, other_reports: [] }),
    next_steps_short: z.array(CaseItemSchema).default([]),
    /** What the review team (specialists, Interim Doctor) found, only when verified against the fact ledger. */
    team_findings: z
      .object({
        default: z.array(CaseItemSchema.extend({ specialist: z.string().optional(), importance: z.string().optional() })).default([]),
        details: z.array(CaseItemSchema.extend({ specialist: z.string().optional(), importance: z.string().optional() })).default([]),
      })
      .default({ default: [], details: [] }),
    title_suggestion: z.string().default(""),
    default_words: z.number().default(0),
    prescription_cards: z.array(MedicineCardSchema).default([]),
    test_cards: z.array(TestGroupSchema).default([]),
    tests_glance: z.object({ normal: z.array(z.string()), attention: z.array(z.string()) }).nullable().default(null),
    summary: z.array(CaseItemSchema),
    alerts: z.array(CaseItemSchema),
    timeline: z.array(CaseItemSchema),
    findings: z.array(CaseItemSchema),
    findings_by_area: z.array(z.object({ area: z.string(), items: z.array(CaseItemSchema) })),
    images: z.array(CaseItemSchema),
    image_reports: z.array(CaseItemSchema),
    labs: z.array(CaseItemSchema),
    medicines: z.array(CaseItemSchema),
    tests: z.array(CaseItemSchema),
    /** Tests to discuss from the reviewed table (registry/suggested_tests.yaml): each a question for the doctor, with a
     * Hindi draft line in `text.hi` (reviewed: false). Inserted by code; never dropped. */
    tests_to_discuss: z.array(CaseItemSchema).default([]),
    usual_practice: z.array(CaseItemSchema),
    specialist: z.object({
      who: z.array(z.object({ who: z.string(), why: z.string(), reviewed: z.boolean(), why_i18n: z.record(z.string(), z.string()).optional() })),
      bring: z.array(z.string()),
      bring_i18n: z.record(z.string(), z.array(z.string())).optional(),
    }),
    gaps: z.array(CaseItemSchema),
    /** Records worth asking a hospital or lab for (a missing scan image, a missing prescription, a test result not
     * yet in the records): never advice, only what to collect before the next visit. */
    record_requests: z
      .array(z.object({ text: Text4Schema, kind: z.enum(["result", "prescription", "images", "report"]), evidence: z.array(z.string()) }))
      .default([]),
    questions: z.object({
      current: z.array(QuestionSchema),
      second: z.array(QuestionSchema),
      second_opener: z.string(),
      second_opener_i18n: z.record(z.string(), z.string()).default({}),
    }),
    seek_help: Text4Schema,
    disclaimer: Text4Schema,
    visuals: z.array(VizSpecSchema),
    doctor_view: z.record(z.string(), z.unknown()),
    pack_note: z.string(),
    labels: z.record(z.string(), z.record(z.string(), z.string())),
    section_order: z.array(z.string()),
    protection: z.record(z.string(), z.unknown()),
    guard: z.object({
      status: z.enum(["passed", "passed_with_removals", "blocked"]),
      removed: z.record(z.string(), z.number()),
      fixed: z.array(z.string()),
      remaining: z.array(z.string()),
      uncited: z.number(),
    }),
    evidence_map: z.record(z.string(), EvidenceSchema),
    blocked: z.boolean().optional(),
  })
  .strict();
export type CaseReport = z.infer<typeof CaseReportSchema>;
export type RecordRequest = CaseReport["record_requests"][number];

export const DoctorLineSchema = Line;

/** The text to show for the person's chosen language and reading level. Anything missing falls back to English. */
export function pick(t: Text4, lang: Lang, level: ReadingLevel = "simple"): string {
  if (lang === "hi") return t.hi || t.en;
  if (lang === "hinglish") return t.hinglish || t.en;
  return level === "simple" ? t.simple || t.en : t.en;
}

/** A plain string with optional translations (`i18n`): the chosen language when there is one, else English. */
export function trStr(en: string, i18n: Record<string, string> | undefined, lang: Lang): string {
  return lang === "en" ? en : (i18n?.[lang] ?? en);
}

/** True when this text was not translated, so the page can say the English is shown. */
export function untranslated(t: Text4, lang: Lang): boolean {
  // A line with its own Hindi (the registry `hi:` drafts) counts as translated for Hindi even when Hinglish is not.
  if (lang === "hi" && t.hi && t.hi !== t.en) return false;
  return lang !== "en" && t.translated === false;
}

/** The "Tests to discuss" lines in the person's language (Hindi from the registry's `hi:` drafts). */
export function testsToDiscuss(report: Pick<CaseReport, "tests_to_discuss">, lang: Lang, level: ReadingLevel = "simple"): string[] {
  return (report.tests_to_discuss ?? []).map((item) => pick(item.text, lang, level));
}
