"use client";

import type { VizSpec } from "@/domain/case-report";
import { Gantt, Points, RangeRows, Stacked, parseData } from "./viz-data";

/* Colour-blind-safe palette (Okabe-Ito): blue for normal, orange for outside the range or a conflict. Red is not used
   for anything else, and every colour is paired with a shape or words. */
const BLUE = "#0072B2";
const ORANGE = "#D55E00";
const GREY = "#6b7280";
const BAND = "#cfe3f3";

function dayNumber(iso: string): number {
  return Date.parse(`${iso}T00:00:00Z`) / 86_400_000;
}

export function RangeBullets({ spec }: { spec: VizSpec }) {
  const d = parseData(RangeRows, spec);
  if (!d) return null;
  return (
    <ul className="space-y-3" data-testid="viz-range-bullets">
      {d.rows.map((r) => {
        const value = r.value ?? 0;
        const hasBand = r.low !== null && r.high !== null;
        const lo = hasBand ? (r.low as number) : value;
        const hi = hasBand ? (r.high as number) : value;
        const pad = Math.max((hi - lo) * 0.6, Math.abs(value) * 0.1, 1);
        const min = Math.min(lo, value) - pad;
        const max = Math.max(hi, value) + pad;
        const x = (v: number) => ((v - min) / (max - min)) * 100;
        const out = r.status === "low" || r.status === "high";
        const word = r.status === "low" ? "below range" : r.status === "high" ? "above range" : r.status === "normal" ? "in range" : "cannot be classified";
        return (
          <li key={r.id} className="grid grid-cols-[minmax(0,9rem)_1fr] items-center gap-3 sm:grid-cols-[12rem_1fr_9rem]">
            <span className="truncate text-sm">{r.name}</span>
            <svg viewBox="0 0 100 14" className="h-6 w-full" aria-hidden>
              {hasBand && <rect x={x(lo)} y={3} width={Math.max(x(hi) - x(lo), 0.5)} height={8} rx={2} fill={BAND} />}
              <line x1={0} x2={100} y1={7} y2={7} stroke="#d1d5db" strokeWidth={0.4} />
              {out ? (
                <polygon points={`${x(value)},1.5 ${x(value) + 2.4},12.5 ${x(value) - 2.4},12.5`} fill={ORANGE} />
              ) : r.status === "normal" ? (
                <circle cx={x(value)} cy={7} r={2.6} fill={BLUE} />
              ) : (
                <rect x={x(value) - 2.2} y={4.8} width={4.4} height={4.4} fill="none" stroke={GREY} strokeWidth={0.8} />
              )}
            </svg>
            <span className="col-span-2 text-xs text-muted-foreground sm:col-span-1">
              {r.value} {r.unit ?? ""} · {word}
            </span>
          </li>
        );
      })}
    </ul>
  );
}

function LineChart({ spec, band, yMin, yMax }: { spec: VizSpec; band?: [number, number] | null; yMin?: number; yMax?: number }) {
  const d = parseData(Points, spec);
  if (!d || d.points.length < 2) return null;
  const pts = d.points;
  const xs = pts.map((p) => dayNumber(p.date));
  const x0 = Math.min(...xs);
  const x1 = Math.max(...xs);
  const vals = pts.map((p) => p.value);
  const lo = yMin ?? Math.min(...vals, band ? band[0] : Infinity);
  const hi = yMax ?? Math.max(...vals, band ? band[1] : -Infinity);
  const pad = (hi - lo || 1) * 0.15;
  const y = (v: number) => 60 - ((v - (lo - pad)) / (hi + pad - (lo - pad))) * 54;
  const x = (v: number) => 12 + ((v - x0) / (x1 - x0 || 1)) * 176;
  return (
    <svg viewBox="0 0 200 76" className="h-44 w-full" role="img" aria-label={spec.alt_text}>
      {band && <rect x={12} y={y(band[1])} width={176} height={Math.max(y(band[0]) - y(band[1]), 1)} fill={BAND} />}
      <line x1={12} x2={188} y1={60} y2={60} stroke="#d1d5db" strokeWidth={0.5} />
      <polyline points={pts.map((p, i) => `${x(xs[i])},${y(p.value)}`).join(" ")} fill="none" stroke={BLUE} strokeWidth={1.2} />
      {pts.map((p, i) => {
        const out = p.status === "low" || p.status === "high";
        return out ? (
          <polygon key={p.id} points={`${x(xs[i])},${y(p.value) - 3} ${x(xs[i]) + 2.8},${y(p.value) + 2.5} ${x(xs[i]) - 2.8},${y(p.value) + 2.5}`} fill={ORANGE} />
        ) : (
          <circle key={p.id} cx={x(xs[i])} cy={y(p.value)} r={2.4} fill={BLUE} />
        );
      })}
      {pts.map((p, i) => (
        <text key={`t${p.id}`} x={x(xs[i])} y={y(p.value) - 5} textAnchor="middle" fontSize={5} fill="currentColor">
          {p.value}
        </text>
      ))}
      <text x={12} y={72} fontSize={5} fill={GREY}>{pts[0].date}</text>
      <text x={188} y={72} fontSize={5} fill={GREY} textAnchor="end">{pts[pts.length - 1].date}</text>
    </svg>
  );
}

export function TrendLine({ spec }: { spec: VizSpec }) {
  return <LineChart spec={spec} band={spec.reference_band} />;
}

export function SymptomLine({ spec }: { spec: VizSpec }) {
  return <LineChart spec={spec} yMin={0} yMax={10} />;
}

export function MedGantt({ spec }: { spec: VizSpec }) {
  const d = parseData(Gantt, spec);
  if (!d) return null;
  const starts = d.rows.flatMap((r) => (r.start ? [dayNumber(r.start)] : []));
  const ends = d.rows.flatMap((r) => (r.end ? [dayNumber(r.end)] : []));
  const x0 = Math.min(...starts);
  const x1 = Math.max(...starts, ...ends, x0 + 1);
  const x = (v: number) => 4 + ((v - x0) / (x1 - x0)) * 150;
  return (
    <svg viewBox={`0 0 200 ${10 + d.rows.length * 12}`} className="w-full" role="img" aria-label={spec.alt_text}>
      {d.rows.map((r, i) =>
        r.start ? (
          <g key={r.id}>
            <text x={2} y={9 + i * 12} fontSize={4.5} fill="currentColor">{r.name}</text>
            <rect x={x(dayNumber(r.start))} y={11 + i * 12 - 4} width={Math.max(x(r.end ? dayNumber(r.end) : x1) - x(dayNumber(r.start)), 2)} height={4} rx={1} fill={BLUE} />
            {!r.end && <polygon points={`${x(x1)},${11 + i * 12 - 5} ${x(x1) + 4},${11 + i * 12 - 2} ${x(x1)},${11 + i * 12 + 1}`} fill={BLUE} />}
          </g>
        ) : null,
      )}
    </svg>
  );
}

/** One 100% stacked bar. Never a pie. Each segment is also named with its count. */
export function StackedBar({ spec }: { spec: VizSpec }) {
  const d = parseData(Stacked, spec);
  if (!d) return null;
  const fills: Record<string, string> = { normal: BLUE, low: ORANGE, high: ORANGE, "not classifiable": "#9ca3af", "no range": "#d1d5db" };
  let acc = 0;
  return (
    <div>
      <svg viewBox="0 0 100 10" className="h-8 w-full" role="img" aria-label={spec.alt_text}>
        {d.parts.map((p) => {
          const rect = <rect key={p.label} x={acc} y={0} width={p.pct} height={10} fill={fills[p.label] ?? GREY} stroke="#fff" strokeWidth={0.4} />;
          acc += p.pct;
          return rect;
        })}
      </svg>
      <ul className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground">
        {d.parts.map((p) => (
          <li key={p.label}>
            <span aria-hidden className="mr-1 inline-block size-2.5 rounded-sm align-middle" style={{ background: fills[p.label] ?? GREY }} />
            {p.label}: {p.count} ({p.pct}%)
          </li>
        ))}
      </ul>
    </div>
  );
}
