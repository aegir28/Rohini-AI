import { z } from "zod";
import type { VizSpec } from "@/domain/case-report";

/** The `data` of each chart type, checked at render time: a malformed spec falls back to its text, never a broken chart. */
const num = z.number().nullable();
export const RangeRows = z.object({
  date: z.string(),
  rows: z.array(
    z.object({
      id: z.string(),
      name: z.string(),
      value: num,
      unit: z.string().nullable(),
      low: num,
      high: num,
      status: z.string(),
    }),
  ),
});
export const Points = z.object({
  points: z.array(z.object({ id: z.string(), date: z.string(), value: z.number(), status: z.string().optional(), name: z.string().optional() })),
});
export const Swimlane = z.object({
  items: z.array(
    z.object({
      id: z.string(),
      lane: z.string(),
      date: z.string(),
      label: z.string(),
      precision: z.string(),
      tolerance_days: z.number(),
      source: z.string(),
      conflict: z.boolean().optional(),
    }),
  ),
  lanes: z.array(z.string()),
});
export const Gantt = z.object({
  rows: z.array(z.object({ id: z.string(), name: z.string(), start: z.string().nullable(), end: z.string().nullable(), dose: z.string().nullable() })),
});
export const Cards = z.object({
  cards: z.array(
    z.object({
      id: z.string(),
      rule_id: z.string(),
      severity: z.string(),
      text: z.string(),
      side_by_side: z.array(z.tuple([z.string(), z.string()])),
    }),
  ),
});
export const Checklist = z.object({
  rows: z.array(z.object({ id: z.string(), item: z.string(), status: z.string(), why: z.string() })),
});
export const Body = z.object({
  areas: z.array(z.object({ region: z.string(), side: z.string(), entity_ids: z.array(z.string()), labels: z.array(z.string()) })),
});
export const ImageData = z.object({
  doc_id: z.string().nullable().optional(),
  observations: z.array(z.object({ text: z.string(), bbox: z.array(z.number()).nullable() })),
  checklist: z.array(
    z.object({
      item: z.string(),
      answer: z.string(),
      view: z.string().nullable().optional(),
      region_bbox: z.array(z.number()).nullable().optional(),
      agrees_with_report: z.boolean().nullable().optional(),
      confidence: z.number(),
    }),
  ),
});
export const Donut = z.object({
  parts: z.array(z.object({ label: z.string(), status: z.string(), count: z.number(), pct: z.number(), entity_ids: z.array(z.string()) })),
  total: z.number(),
});
export const Bars = z.object({
  bars: z.array(z.object({ id: z.string(), label: z.string(), value: z.number(), entity_ids: z.array(z.string()) })),
  unit: z.string().optional(),
});
export const Compare = z.object({ before_doc: z.string(), after_doc: z.string() });

export function parseData<T extends z.ZodType>(schema: T, spec: VizSpec): z.infer<T> | null {
  const r = schema.safeParse(spec.data);
  return r.success ? r.data : null;
}
