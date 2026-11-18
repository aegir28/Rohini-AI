import type { TrendSeries } from "@/domain/types";

const W = 220;
const H = 56;
const PAD = 6;

/** A small line of one value over time, with the laboratory's printed range as a light band. Drawn by hand: no chart library. */
export function Spark({ series }: { series: TrendSeries }) {
  const pts = series.points;
  const values = pts.map((p) => p.value);
  const lo = Math.min(...values, series.range?.low ?? Infinity);
  const hi = Math.max(...values, series.range?.high ?? -Infinity);
  const span = hi - lo || 1;
  const y = (v: number) => H - PAD - ((v - lo) / span) * (H - 2 * PAD);
  const t0 = Date.parse(pts[0].date);
  const t1 = Date.parse(pts[pts.length - 1].date);
  const x = (d: string) => PAD + (t1 === t0 ? 0 : ((Date.parse(d) - t0) / (t1 - t0)) * (W - 2 * PAD));
  const line = pts.map((p) => `${x(p.date).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ");
  const band = series.range && series.range.low !== undefined && series.range.high !== undefined ? { top: y(series.range.high), bottom: y(series.range.low) } : null;
  return (
    <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={series.summary} className="h-14 w-full max-w-[220px]">
      {band && <rect x={0} y={band.top} width={W} height={Math.max(band.bottom - band.top, 1)} className="fill-muted" />}
      <polyline points={line} fill="none" strokeWidth={2} className="stroke-foreground" />
      {pts.map((p) => (
        <circle key={`${p.date}-${p.caseId}`} cx={x(p.date)} cy={y(p.value)} r={3} className="fill-foreground" />
      ))}
    </svg>
  );
}
