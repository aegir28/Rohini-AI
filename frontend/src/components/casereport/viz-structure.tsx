"use client";

import { AlertTriangle, CheckCircle2, CircleSlash } from "lucide-react";
import type { VizSpec } from "@/domain/case-report";
import { cn } from "@/lib/utils";
import { EvidenceChips } from "./evidence";
import { Body, Cards, Checklist, Swimlane, parseData } from "./viz-data";

const BLUE = "#0072B2";
const ORANGE = "#D55E00";
const GREY = "#6b7280";
const day = (iso: string) => Date.parse(`${iso}T00:00:00Z`) / 86_400_000;

/** Swimlanes: one lane per kind of record, one marker per dated item. An item on a conflicting date is a diamond. */
export function SwimlaneTimeline({ spec }: { spec: VizSpec }) {
  const d = parseData(Swimlane, spec);
  if (!d) return null;
  const xs = d.items.map((i) => day(i.date));
  const x0 = Math.min(...xs);
  const x1 = Math.max(...xs);
  const x = (v: number) => 34 + ((v - x0) / (x1 - x0 || 1)) * 156;
  const laneY = (lane: string) => 12 + d.lanes.indexOf(lane) * 16;
  const height = 22 + d.lanes.length * 16;
  return (
    <svg viewBox={`0 0 200 ${height}`} className="w-full" role="img" aria-label={spec.alt_text} data-testid="viz-swimlane">
      {d.lanes.map((lane) => (
        <g key={lane}>
          <text x={1} y={laneY(lane) + 2} fontSize={4.2} fill={GREY}>{lane}</text>
          <line x1={34} x2={192} y1={laneY(lane)} y2={laneY(lane)} stroke="#e5e7eb" strokeWidth={0.5} />
        </g>
      ))}
      {d.items.map((i) => {
        const cx = x(day(i.date));
        const cy = laneY(i.lane);
        return (
          <g key={i.id}>
            <title>{`${i.date}: ${i.label}`}</title>
            {i.conflict ? (
              <polygon points={`${cx},${cy - 4} ${cx + 3.5},${cy} ${cx},${cy + 4} ${cx - 3.5},${cy}`} fill={ORANGE} />
            ) : i.precision === "approx" ? (
              <circle cx={cx} cy={cy} r={2.6} fill="#fff" stroke={BLUE} strokeWidth={0.9} strokeDasharray="1.2 1" />
            ) : (
              <circle cx={cx} cy={cy} r={2.6} fill={BLUE} />
            )}
          </g>
        );
      })}
      <text x={34} y={height - 2} fontSize={4.5} fill={GREY}>{[...d.items].sort((a, b) => a.date.localeCompare(b.date))[0].date}</text>
      <text x={192} y={height - 2} fontSize={4.5} fill={GREY} textAnchor="end">{[...d.items].sort((a, b) => b.date.localeCompare(a.date))[0].date}</text>
    </svg>
  );
}

/** Where two records disagree, side by side. Orange is used for a conflict; the wording stays a question, not a verdict. */
export function ConflictCards({ spec, texts }: { spec: VizSpec; texts: (id: string) => string }) {
  const d = parseData(Cards, spec);
  if (!d) return null;
  return (
    <ul className="space-y-3" data-testid="viz-conflict-cards">
      {d.cards.map((c) => (
        <li key={c.id} className="rounded-lg border-l-4 bg-muted/30 p-3" style={{ borderLeftColor: c.severity === "info" || c.severity === "low" ? GREY : ORANGE }}>
          <p className="flex items-start gap-2 text-sm">
            <AlertTriangle aria-hidden className="mt-0.5 size-4 shrink-0" style={{ color: c.severity === "info" || c.severity === "low" ? GREY : ORANGE }} />
            <span>{texts(c.id) || c.text}</span>
          </p>
          {c.side_by_side.length > 0 && (
            <dl className="mt-2 grid grid-cols-2 gap-2 text-xs">
              {c.side_by_side.map(([where, says]) => (
                <div key={where} className="rounded border bg-background p-2">
                  <dt className="font-medium">{where}</dt>
                  <dd className="text-muted-foreground">{says}</dd>
                </div>
              ))}
            </dl>
          )}
          <EvidenceChips ids={[c.id]} />
        </li>
      ))}
    </ul>
  );
}

export function StatusChecklist({ spec }: { spec: VizSpec }) {
  const d = parseData(Checklist, spec);
  if (!d) return null;
  return (
    <ul className="divide-y rounded-lg border" data-testid="viz-status-checklist">
      {d.rows.map((r) => {
        const found = r.status === "in records";
        return (
          <li key={r.id} className="flex items-start gap-3 p-3 text-sm">
            {found ? <CheckCircle2 aria-hidden className="mt-0.5 size-4 shrink-0" style={{ color: BLUE }} /> : <CircleSlash aria-hidden className="mt-0.5 size-4 shrink-0 text-amber-700" />}
            <span className="flex-1">
              {r.item}
              {r.why && <span className="block text-xs text-muted-foreground">{r.why}</span>}
            </span>
            <span className={cn("shrink-0 text-xs font-medium", found ? "text-sky-800" : "text-amber-800")}>{found ? "In the records" : "Not found"}</span>
          </li>
        );
      })}
    </ul>
  );
}

/* A simple front-view figure. The person's right is on the left of the picture, as on a chart. Each region is a shape
   that is filled when the records mention it, and every region named is also listed in words below. */
const REGIONS: Record<string, { r?: [number, number, number, number]; c?: [number, number, number]; side?: boolean }> = {
  head: { c: [50, 9, 7] },
  neck: { r: [47, 16, 6, 5] },
  chest: { r: [36, 21, 28, 18] },
  back: { r: [36, 21, 28, 18] },
  shoulder: { c: [33, 24, 4.5], side: true },
  arm: { r: [26, 26, 7, 17], side: true },
  elbow: { c: [29, 44, 3.5], side: true },
  forearm: { r: [24, 46, 6, 16], side: true },
  wrist: { c: [27, 64, 3], side: true },
  hand: { r: [23, 66, 8, 9], side: true },
  hip: { c: [41, 44, 5], side: true },
  thigh: { r: [37, 48, 11, 21], side: true },
  knee: { c: [42, 71, 4.5], side: true },
  leg: { r: [38, 76, 9, 20], side: true },
  ankle: { c: [42, 98, 3], side: true },
  foot: { r: [37, 100, 11, 5], side: true },
};

export function BodyMap({ spec }: { spec: VizSpec }) {
  const d = parseData(Body, spec);
  if (!d) return null;
  const shapes: React.ReactNode[] = [];
  d.areas.forEach((a, n) => {
    const def = REGIONS[a.region];
    if (!def) return;
    const sides = a.side === "both" || !def.side ? ["right", "left"] : [a.side];
    sides.forEach((side) => {
      const mirror = def.side && side === "left";
      const key = `${a.region}-${side}-${n}`;
      if (def.c) {
        const [cx, cy, r] = def.c;
        shapes.push(<circle key={key} cx={mirror ? 100 - cx : cx} cy={cy} r={r} fill={ORANGE} opacity={0.85} />);
      } else if (def.r) {
        const [rx, ry, w, h] = def.r;
        shapes.push(<rect key={key} x={mirror ? 100 - rx - w : rx} y={ry} width={w} height={h} rx={2} fill={ORANGE} opacity={0.85} />);
      }
    });
  });
  return (
    <div className="flex flex-wrap items-center gap-6" data-testid="viz-body-map">
      <svg viewBox="0 0 100 108" className="h-52 w-auto" role="img" aria-label={spec.alt_text}>
        <g fill="#e5e7eb" stroke="#9ca3af" strokeWidth={0.5}>
          <circle cx={50} cy={9} r={7} />
          <rect x={36} y={21} width={28} height={26} rx={4} />
          <rect x={23} y={24} width={10} height={40} rx={4} />
          <rect x={67} y={24} width={10} height={40} rx={4} />
          <rect x={37} y={47} width={11} height={50} rx={4} />
          <rect x={52} y={47} width={11} height={50} rx={4} />
        </g>
        {shapes}
        <text x={2} y={6} fontSize={4} fill={GREY}>R</text>
        <text x={95} y={6} fontSize={4} fill={GREY}>L</text>
      </svg>
      <ul className="space-y-1 text-sm">
        {d.areas.map((a) => (
          <li key={`${a.side}:${a.region}`}>
            <span className="font-medium capitalize">{a.side === "both" ? "" : `${a.side} `}{a.region}</span>
            <span className="text-muted-foreground">: {a.labels.slice(0, 2).join("; ")}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
