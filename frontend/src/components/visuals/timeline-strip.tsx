import type { TimelineModel } from "@/lib/visuals/timeline";

const W = 420;
const H = 170;
const PAD = 40;

/** Dated events on a proportional axis. Approximate dates are hollow, conflicting dates are diamonds. */
export function JourneyTimelineStrip({ model }: { model: TimelineModel }) {
  if (model.points.length < 2) return null;
  const x = (v: number) => PAD + v * (W - 2 * PAD);
  const label = (t: string) => (t.length > 15 ? `${t.slice(0, 14)}…` : t);
  // A label is drawn only when it would not run into the previous one on the same row. The marker is always drawn and
  // every event is named in the list under the picture, so nothing is hidden, only decluttered.
  const CHAR = 6.2;
  const edge: Record<"up" | "down", number> = { up: -Infinity, down: -Infinity };
  const shown = new Set<string>();
  model.points.forEach((p, i) => {
    const row = i % 2 === 0 ? "up" : "down";
    const w = Math.max(label(p.title).length, p.date.length + (p.precision === "approx" ? 9 : 0)) * CHAR;
    const cx = x(p.x);
    const left = p.x < 0.15 ? cx : p.x > 0.85 ? cx - w : cx - w / 2;
    if (left > edge[row] + 4) {
      shown.add(p.id);
      edge[row] = left + w;
    }
  });
  return (
    <figure className="space-y-2" data-testid="timeline-strip">
      <figcaption className="font-medium">Your records on a time line</figcaption>
      <svg
        viewBox={`0 0 ${W} ${H}`}
        role="img"
        aria-label={`Time line from ${model.from} to ${model.to}: ${model.points.map((p) => `${p.date} ${p.title}`).join("; ")}`}
        className="h-auto w-full max-w-xl text-foreground"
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
              {shown.has(p.id) && (
                <>
                  <text x={cx} y={up ? H / 2 - 24 : H / 2 + 36} textAnchor={anchor} className="fill-current text-[12px]">
                    {label(p.title)}
                  </text>
                  <text x={cx} y={up ? H / 2 - 11 : H / 2 + 49} textAnchor={anchor} className="fill-current text-[11px] text-muted-foreground">
                    {p.date}
                    {p.precision === "approx" ? " (approx.)" : ""}
                  </text>
                </>
              )}
            </g>
          );
        })}
      </svg>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-muted-foreground" aria-label="How to read the markers">
        <li>● exact day</li>
        <li>○ month or approximate date</li>
        <li>◆ two versions of this date in your records</li>
      </ul>
      <details className="text-sm">
        <summary className="cursor-pointer text-primary">Show the events as a list</summary>
        <ol className="mt-2 space-y-1">
          {model.points.map((p) => (
            <li key={p.id}>
              <span className="text-muted-foreground">{p.date}{p.precision === "approx" ? " (approximate)" : ""}</span> · {p.title}
              {p.conflict ? " · two versions of this date in your records" : ""}
            </li>
          ))}
        </ol>
      </details>
      {model.gaps > 0 && <p className="text-xs text-muted-foreground">{model.gaps} possible gap{model.gaps === 1 ? "" : "s"} in the records are listed in the full time line.</p>}
      <p className="text-xs text-muted-foreground">Source: dates written in your uploaded documents. Events without a readable date are not placed.</p>
    </figure>
  );
}
