import { z } from "zod";

/**
 * `case_report.v3`: the JSON the case-report page is generated from. Every claim is an item that carries the ids of
 * the entities it rests on (`evidence`), looked up in `evidence_map`. Text a rule wrote comes in four registers;
 * `translated: false` means the English is repeated and the page says so.
 *
 * There is deliberately no file, download or export field anywhere in this contract.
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
    /** What SevoAI found, in simple words, before any question: tests, prescription, scans, timeline, what is unknown. */
    understanding: z.array(CaseItemSchema).default([]),
    /** Who to see first and which tests are worth raising with a doctor. */
    next_steps: z.array(CaseItemSchema).default([]),
    /** Short notes to the person (for example: part of a prescription could not be read). */
    notes: z.array(CaseItemSchema).default([]),
    day_of_illness: z
      .object({ day: z.number(), onset: z.string().nullable(), today: z.string(), evidence: z.array(z.string()) })
      .nullable()
      .default(null),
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
    usual_practice: z.array(CaseItemSchema),
    specialist: z.object({
      who: z.array(z.object({ who: z.string(), why: z.string(), reviewed: z.boolean(), why_i18n: z.record(z.string(), z.string()).optional() })),
      bring: z.array(z.string()),
      bring_i18n: z.record(z.string(), z.array(z.string())).optional(),
    }),
    gaps: z.array(CaseItemSchema),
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
  return lang !== "en" && t.translated === false;
}
