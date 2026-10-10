import type { TimelineModel } from "@/lib/visuals/timeline";

const W = 640;
const H = 150;
const PAD = 32;

/** Dated events on a proportional axis. Approximate dates are hollow, conflicting dates are diamonds. */
export function JourneyTimelineStrip({ model }: { model: TimelineModel }) {
  if (model.points.length < 2) return null;
  const x = (v: number) => PAD + v * (W - 2 * PAD);
  const label = (t: string) => (t.length > 26 ? `${t.slice(0, 25)}…` : t);
  return (
    <figure className="space-y-2" data-testid="timeline-strip">
      <figcaption className="font-medium">Your records on a time line</figcaption>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label={`Time line from ${model.from} to ${model.to}: ${model.points.map((p) => `${p.date} ${p.title}`).join("; ")}`}
        className="h-auto w-full text-foreground"
      >
        <line x1={PAD} x2={W - PAD} y1={H / 2} y2={H / 2} strokeWidth={2} className="stroke-current text-border" />
        {model.points.map((p, i) => {
          const up = i % 2 === 0;
          const cx = x(p.x);
          const anchor = p.x < 0.15 ? "start" : p.x > 0.85 ? "end" : "middle";
          return (
            <g key={p.id}>
              {p.conflict ? (
                <polygon points={`${cx},${H / 2 - 8} ${cx + 8},${H / 2} ${cx},${H / 2 + 8} ${cx - 8},${H / 2}`} className="fill-amber-300 stroke-current" strokeWidth={2} />
              ) : (
                <circle cx={cx} cy={H / 2} r={6} strokeWidth={2} className={p.precision === "day" ? "fill-current stroke-current text-primary" : "fill-background stroke-current text-primary"} />
              )}
              <text x={cx} y={up ? H / 2 - 22 : H / 2 + 32} textAnchor={anchor} className="fill-current text-[10px]">
                {label(p.title)}
              </text>
              <text x={cx} y={up ? H / 2 - 11 : H / 2 + 43} textAnchor={anchor} className="fill-current text-[10px] text-muted-foreground">
                {p.date}
                {p.precision === "approx" ? " (approx.)" : ""}
              </text>
            </g>
          );
        })}
      </svg>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground" aria-label="How to read the markers">
        <li>● exact day</li>
        <li>○ month or approximate date</li>
        <li>◆ two versions of this date in your records</li>
      </ul>
      {model.gaps > 0 && <p className="text-xs text-muted-foreground">{model.gaps} possible gap{model.gaps === 1 ? "" : "s"} in the records are listed in the full time line.</p>}
      <p className="text-xs text-muted-foreground">Source: dates written in your uploaded documents. Events without a readable date are not placed.</p>
    </figure>
  );
}
