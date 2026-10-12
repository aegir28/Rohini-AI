"use client";

import type { VizSpec } from "@/domain/case-report";
import { useDashboard } from "./filter";
import { usePalette } from "./palette";
import { Body, parseData } from "./viz-data";

/* A simple front-view figure. The person's right is on the left of the picture, as on a chart. Each region is a
   shape that fills when the records mention it; every named region is also listed in words, and a click filters the
   rest of the dashboard to what the records say about it. */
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
  const { select, matches } = useDashboard();
  const p = usePalette();
  if (!d) return null;
  const shapes: React.ReactNode[] = [];
  d.areas.forEach((a, n) => {
    const def = REGIONS[a.region];
    if (!def) return;
    const sides = a.side === "both" || !def.side ? ["right", "left"] : [a.side];
    const label = `${a.side === "both" ? "" : `${a.side} `}${a.region}`;
    sides.forEach((side) => {
      const mirror = def.side && side === "left";
      const common = {
        key: `${a.region}-${side}-${n}`,
        fill: p.attention,
        opacity: matches(a.entity_ids) ? 0.9 : 0.2,
        className: "cursor-pointer transition-opacity hover:opacity-100",
        onClick: () => select(label, a.entity_ids),
        role: "button" as const,
        "aria-label": `Show what the records say about the ${label}`,
      };
      if (def.c) {
        const [cx, cy, r] = def.c;
        shapes.push(
          <circle {...common} cx={mirror ? 100 - cx : cx} cy={cy} r={r}>
            <title>{label}</title>
          </circle>,
        );
      } else if (def.r) {
        const [rx, ry, w, h] = def.r;
        shapes.push(
          <rect {...common} x={mirror ? 100 - rx - w : rx} y={ry} width={w} height={h} rx={2}>
            <title>{label}</title>
          </rect>,
        );
      }
    });
  });
  return (
    <div className="flex flex-wrap items-center gap-6" data-testid="viz-body-map">
      <svg viewBox="0 0 100 108" className="h-56 w-auto" role="img" aria-label={spec.alt_text}>
        <g fill={p.grid} stroke={p.neutral} strokeWidth={0.5} opacity={0.7}>
          <circle cx={50} cy={9} r={7} />
          <rect x={36} y={21} width={28} height={26} rx={4} />
          <rect x={23} y={24} width={10} height={40} rx={4} />
          <rect x={67} y={24} width={10} height={40} rx={4} />
          <rect x={37} y={47} width={11} height={50} rx={4} />
          <rect x={52} y={47} width={11} height={50} rx={4} />
        </g>
        {shapes}
        <text x={2} y={6} fontSize={4} fill={p.muted}>R</text>
        <text x={95} y={6} fontSize={4} fill={p.muted}>L</text>
      </svg>
      <ul className="space-y-1 text-sm">
        {d.areas.map((a) => (
          <li key={`${a.side}:${a.region}`}>
            <button type="button" onClick={() => select(`${a.side === "both" ? "" : `${a.side} `}${a.region}`, a.entity_ids)} className="text-left hover:underline">
              <span className="font-medium capitalize">{a.side === "both" ? "" : `${a.side} `}{a.region}</span>
              <span className="text-muted-foreground">: {a.labels.slice(0, 2).join("; ")}</span>
            </button>
          </li>
        ))}
      </ul>
    </div>
  );
}
