import type { PatientReport, ReportItem } from "@/domain/types";

/**
 * Laboratory trends, built ONLY from the verified test rows of the report (section 4). Nothing is estimated:
 * a value is plotted only when the document states a plain number, a date is used only when the record states one,
 * and a reference range is drawn only when the document states it and every plotted result carries the same one.
 */

export type RangePosition = "above" | "below" | "within" | "unknown" | "missing";

export interface ParsedRange {
  low?: number;
  high?: number;
  text: string;
}

export interface LabPoint {
  itemId: string;
  evidenceIds: string[];
  date?: string;
  value?: number;
  valueText: string;
  unit?: string;
  range?: ParsedRange;
  position: RangePosition;
  markedByDocument?: string;
  quote?: string;
}

export interface LabSeries {
  key: string;
  name: string;
  unit?: string;
  /** Dated points, oldest first. */
  points: LabPoint[];
  /** Results with no readable date or no number: listed, never plotted. */
  notPlotted: LabPoint[];
  /** True when at least two dated numeric results share a unit. */
  chartable: boolean;
  /** The range shown as a band: only when every plotted point states the identical range. */
  band?: ParsedRange;
  notes: string[];
}

const NUMBER = /^([-+]?\d+(?:\.\d+)?)\s*(.*)$/;
const ISO_DAY = /^\d{4}-\d{2}-\d{2}$/;

export function normalizeName(name: string): string {
  return name.toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
}

/** "4.0-5.6", "4.0 – 5.6", "4 to 5.6", "<5.7", ">3". Anything else stays text only (no band is invented). */
export function parseRange(text: string | undefined): ParsedRange | undefined {
  if (!text) return undefined;
  const t = text.trim();
  const between = t.match(/^([-+]?\d+(?:\.\d+)?)\s*(?:-|–|—|to)\s*([-+]?\d+(?:\.\d+)?)/i);
  if (between) {
    const low = Number(between[1]);
    const high = Number(between[2]);
    return low <= high ? { low, high, text: t } : { text: t };
  }
  const upper = t.match(/^(?:<|≤|up to)\s*([-+]?\d+(?:\.\d+)?)/i);
  if (upper) return { high: Number(upper[1]), text: t };
  const lower = t.match(/^(?:>|≥)\s*([-+]?\d+(?:\.\d+)?)/);
  if (lower) return { low: Number(lower[1]), text: t };
  return { text: t };
}

function position(value: number | undefined, range: ParsedRange | undefined): RangePosition {
  if (value === undefined) return "missing";
  if (!range || (range.low === undefined && range.high === undefined)) return "unknown";
  if (range.high !== undefined && value > range.high) return "above";
  if (range.low !== undefined && value < range.low) return "below";
  return "within";
}

/** The number and unit exactly as the document states them; null when they are not a plain, unambiguous number. */
export function parseValue(value: string | undefined, unit: string | undefined): { value: number; unit?: string } | null {
  if (!value) return null;
  const m = value.trim().match(NUMBER);
  if (!m) return null; // "<5", "negative", prose: shown as text, never plotted
  const inline = m[2].trim();
  if (inline && unit && inline.toLowerCase() !== unit.trim().toLowerCase()) return null; // two different units: ambiguous
  const u = (unit ?? inline) || undefined;
  return { value: Number(m[1]), unit: u?.trim() || undefined };
}

function isLab(item: ReportItem): boolean {
  return item.kind === "patient_fact" && item.meta?.kind === "lab" && !!item.id;
}

function toPoint(item: ReportItem): LabPoint {
  const meta = item.meta ?? {};
  const rawResult = meta.value ?? "";
  const parsed = parseValue(meta.value, meta.unit);
  const dateText = meta.date ?? "";
  const date = ISO_DAY.test(dateText) || /^\d{4}-\d{2}$/.test(dateText) ? dateText : undefined;
  const range = parseRange(meta.reference_range);
  const missing = !rawResult && /no result is written/i.test(meta.result ?? "");
  return {
    itemId: item.id as string,
    evidenceIds: item.evidenceIds,
    date,
    value: parsed?.value,
    valueText: missing ? "No result written in the record" : rawResult || meta.result || "",
    unit: parsed?.unit ?? meta.unit,
    range,
    position: missing ? "missing" : position(parsed?.value, range),
    markedByDocument: meta.marked,
    quote: meta.quote,
  };
}

const sameRange = (a?: ParsedRange, b?: ParsedRange) => !!a && !!b && a.low === b.low && a.high === b.high && (a.low !== undefined || a.high !== undefined);

export function buildLabSeries(report: PatientReport): LabSeries[] {
  const section = report.sections.find((s) => s.number === 4);
  if (!section) return [];
  const groups = new Map<string, { name: string; unit?: string; points: LabPoint[] }>();
  const unitsByName = new Map<string, Set<string>>();
  for (const item of section.items) {
    if (!isLab(item)) continue;
    const point = toPoint(item);
    const name = item.meta?.test ?? item.text;
    const norm = normalizeName(name);
    let unit = point.unit?.trim() || undefined;
    if (point.value === undefined && !unit) {
      // A result with no value has no unit either: it belongs to the test's series when there is exactly one.
      const same = [...groups.entries()].filter(([k]) => k.startsWith(`${norm}|`));
      if (same.length === 1) unit = same[0][1].unit;
    }
    const key = `${norm}|${(unit ?? "").toLowerCase()}`;
    const g = groups.get(key) ?? { name, unit, points: [] };
    g.points.push(point);
    groups.set(key, g);
    const units = unitsByName.get(norm) ?? new Set<string>();
    units.add((unit ?? "").toLowerCase());
    unitsByName.set(norm, units);
  }
  const out: LabSeries[] = [];
  for (const [key, g] of groups) {
    const plotted = g.points.filter((p) => p.date !== undefined && p.value !== undefined);
    const notPlotted = g.points.filter((p) => p.date === undefined || p.value === undefined);
    plotted.sort((a, b) => (a.date as string).localeCompare(b.date as string));
    const chartable = plotted.length >= 2;
    const notes: string[] = [];
    if ((unitsByName.get(normalizeName(g.name))?.size ?? 0) > 1) {
      notes.push("The records give this test in more than one unit. Each unit is shown on its own, never converted.");
    }
    if (notPlotted.some((p) => p.position === "missing")) notes.push("At least one result has no value in the record. That is a missing measurement, not a normal result.");
    if (notPlotted.some((p) => p.value !== undefined && p.date === undefined)) notes.push("Some results have no readable date, so they are listed but not placed on the time axis.");
    const first = plotted[0]?.range;
    const band = chartable && plotted.every((p) => sameRange(p.range, first)) ? first : undefined;
    if (chartable && !band && plotted.some((p) => p.range)) notes.push("The records state different reference ranges for these dates, so no single range is drawn.");
    out.push({ key, name: g.name, unit: g.unit, points: plotted, notPlotted, chartable, band, notes });
  }
  return out;
}
