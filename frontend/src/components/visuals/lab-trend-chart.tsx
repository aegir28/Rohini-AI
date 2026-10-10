import type { LabPoint, LabSeries, RangePosition } from "@/lib/visuals/labs";

// A narrow viewBox: it scales down less on a phone, so tick, value and date labels stay readable.
const W = 420;
const H = 270;
const M = { top: 24, right: 20, bottom: 58, left: 48 };
const MANY_POINTS = 4; // beyond this the date labels are turned so they cannot overlap

export const POSITION_TEXT: Record<RangePosition, string> = {
  above: "above the range stated in the document",
  below: "below the range stated in the document",
  within: "within the range stated in the document",
  unknown: "no range stated, so position unknown",
  missing: "no value in the record",
};

/** A marker whose SHAPE (not just colour) tells above / below / within / unknown. */
function Marker({ x, y, position }: { x: number; y: number; position: RangePosition }) {
  if (position === "above")
    return <polygon points={`${x},${y - 7} ${x - 7},${y + 6} ${x + 7},${y + 6}`} strokeWidth={2} className="fill-current stroke-current text-amber-700" />;
  if (position === "below")
    return <polygon points={`${x},${y + 7} ${x - 7},${y - 6} ${x + 7},${y - 6}`} strokeWidth={2} className="fill-current stroke-current text-amber-700" />;
  if (position === "within") return <circle cx={x} cy={y} r={5.5} strokeWidth={2} className="fill-current stroke-current text-primary" />;
  return <rect x={x - 5} y={y - 5} width={10} height={10} strokeWidth={2} className="fill-background stroke-current text-muted-foreground" />;
}

const dayMs = (iso: string) => Date.parse(iso.length === 7 ? `${iso}-01` : iso);

export function labPlotModel(series: LabSeries) {
  const pts = series.points.filter((p): p is LabPoint & { value: number; date: string } => p.value !== undefined && p.date !== undefined);
  const values = pts.map((p) => p.value);
  const band = series.band;
  const lows = [...values, ...(band?.low !== undefined ? [band.low] : []), ...(band?.high !== undefined ? [band.high] : [])];
  let min = Math.min(...lows);
  let max = Math.max(...lows);
  if (min === max) {
    min -= 1;
    max += 1;
  }
  const pad = (max - min) * 0.12;
  min -= pad;
  max += pad;
  const t0 = dayMs(pts[0].date);
  const t1 = dayMs(pts[pts.length - 1].date);
  const span = t1 - t0;
  const x = (iso: string) => M.left + (span === 0 ? (W - M.left - M.right) / 2 : ((dayMs(iso) - t0) / span) * (W - M.left - M.right));
  const y = (v: number) => M.top + (1 - (v - min) / (max - min)) * (H - M.top - M.bottom);
  return { pts, min, max, x, y, band };
}

export function LabTrendChart({ series }: { series: LabSeries }) {
  if (!series.chartable) return null;
  const { pts, min, max, x, y, band } = labPlotModel(series);
  const unit = series.unit ? ` (${series.unit})` : "";
  const title = `${series.name}${unit}`;
  const ticks = [0, 1, 2, 3].map((i) => min + ((max - min) * i) / 3);
  const description = `${title}: ${pts.map((p) => `${p.date}: ${p.valueText}${p.unit && !p.valueText.includes(p.unit) ? ` ${p.unit}` : ""} (${POSITION_TEXT[p.position]})`).join("; ")}.`;
  return (
    <figure className="space-y-2" data-testid="lab-chart">
      <figcaption className="font-medium">{title}</figcaption>
      <svg viewBox={`0 0 ${W} ${H}`} role="img" aria-label={description} className="h-auto w-full max-w-lg text-foreground">
        {band && (
          <g>
            <rect
              x={M.left}
              width={W - M.left - M.right}
              y={band.high !== undefined ? y(band.high) : M.top}
              height={Math.max(0, (band.low !== undefined ? y(band.low) : H - M.bottom) - (band.high !== undefined ? y(band.high) : M.top))}
              className="fill-current text-primary/10"
            />
            <text x={W - M.right} y={(band.high !== undefined ? y(band.high) : M.top) - 4} textAnchor="end" className="fill-current text-[12px] text-muted-foreground">
              Range stated in your document: {band.text}
            </text>
          </g>
        )}
        <line x1={M.left} y1={H - M.bottom} x2={W - M.right} y2={H - M.bottom} className="stroke-current text-border" />
        <line x1={M.left} y1={M.top} x2={M.left} y2={H - M.bottom} className="stroke-current text-border" />
        {ticks.map((v) => (
          <g key={v}>
            <line x1={M.left - 4} x2={M.left} y1={y(v)} y2={y(v)} className="stroke-current text-border" />
            <text x={M.left - 8} y={y(v) + 4} textAnchor="end" className="fill-current text-[12px] text-muted-foreground">
              {Number(v.toFixed(2))}
            </text>
          </g>
        ))}
        <text x={12} y={H / 2} transform={`rotate(-90 12 ${H / 2})`} textAnchor="middle" className="fill-current text-[12px] text-muted-foreground">
          {series.unit ?? "value as written"}
        </text>
        <polyline fill="none" strokeDasharray="4 3" strokeWidth={1.5} className="stroke-current text-muted-foreground" points={pts.map((p) => `${x(p.date)},${y(p.value)}`).join(" ")} />
        {pts.map((p, i) => (
          <g key={p.itemId}>
            <Marker x={x(p.date)} y={y(p.value)} position={p.position} />
            <text x={x(p.date)} y={y(p.value) - 12} textAnchor="middle" className="fill-current text-[13px] font-medium">
              {p.value}
            </text>
            <text
              x={x(p.date)}
              y={H - M.bottom + 16}
              // The first and last labels are anchored inward so they are never cut off at the edge of the chart.
              textAnchor={pts.length > MANY_POINTS ? "end" : i === 0 ? "start" : i === pts.length - 1 ? "end" : "middle"}
              transform={pts.length > MANY_POINTS ? `rotate(-35 ${x(p.date)} ${H - M.bottom + 16})` : undefined}
              className="fill-current text-[12px] text-muted-foreground"
            >
              {p.date}
            </text>
          </g>
        ))}
      </svg>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground" aria-label="How to read the markers">
        <li>● within the range stated in the document</li>
        <li>▲ above it</li>
        <li>▼ below it</li>
        <li>■ no range stated</li>
      </ul>
      <p className="text-xs text-muted-foreground">
        Source: results written in your uploaded documents, shown on a true date scale. This shows the numbers as written. It does not show why they changed.
      </p>
      <details className="text-sm">
        <summary className="cursor-pointer text-primary">Show the values as a table</summary>
        <table className="mt-2 w-full text-left text-sm">
          <thead>
            <tr>
              <th scope="col" className="pr-4 font-medium">Date</th>
              <th scope="col" className="pr-4 font-medium">Result</th>
              <th scope="col" className="font-medium">Compared with the stated range</th>
            </tr>
          </thead>
          <tbody>
            {[...series.points, ...series.notPlotted].map((p) => (
              <tr key={p.itemId}>
                <td className="pr-4">{p.date ?? "No date in the records"}</td>
                <td className="pr-4">{p.valueText}{p.unit && !p.valueText.includes(p.unit) ? ` ${p.unit}` : ""}</td>
                <td>{POSITION_TEXT[p.position]}{p.range ? ` (${p.range.text})` : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
      {series.notes.map((n) => (
        <p key={n} className="text-xs text-muted-foreground">{n}</p>
      ))}
    </figure>
  );
}

/** Results that cannot be charted (one result, no date, no number) are listed plainly, never drawn as a trend. */
export function LabSingles({ series }: { series: LabSeries[] }) {
  const rows = series.filter((s) => !s.chartable).flatMap((s) => [...s.points, ...s.notPlotted].map((p) => ({ s, p })));
  if (!rows.length) return null;
  return (
    <ul className="space-y-1 text-sm" data-testid="lab-singles">
      {rows.map(({ s, p }) => (
        <li key={p.itemId}>
          <span className="font-medium">{s.name}</span>: {p.valueText}
          {p.unit && !p.valueText.includes(p.unit) ? ` ${p.unit}` : ""} · {p.date ?? "no date in the records"} · {POSITION_TEXT[p.position]}
          {p.range ? ` (${p.range.text})` : ""}
        </li>
      ))}
    </ul>
  );
}
