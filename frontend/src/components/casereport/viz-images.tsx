"use client";

import { useState } from "react";
import type { VizSpec } from "@/domain/case-report";
import { Compare, ImageData, parseData } from "./viz-data";
import { useCaseReportCtx } from "./context";

const ORANGE = "#D55E00";

/**
 * The annotated image viewer. AI observations are drawn only where the report carries a box for them, and they can be
 * switched off. Without a picture to show (the demo has none, and a real one needs a short-lived signed address), the
 * observations and the checklist are still shown in words. Every observation says it needs a clinician to confirm it.
 */
export function ImageViewer({ spec }: { spec: VizSpec }) {
  const d = parseData(ImageData, spec);
  const { imageUrls } = useCaseReportCtx();
  const [boxes, setBoxes] = useState(true);
  if (!d) return null;
  const url = d.doc_id ? imageUrls[d.doc_id] : undefined;
  const boxed = d.observations.filter((o) => o.bbox && o.bbox.length === 4);
  return (
    <div className="space-y-3" data-testid="viz-image-viewer">
      {url ? (
        <div className="relative max-w-md overflow-hidden rounded-lg border">
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={url} alt={spec.alt_text} className="block w-full" />
          {boxes && (
            <svg viewBox="0 0 1 1" preserveAspectRatio="none" className="pointer-events-none absolute inset-0 size-full" aria-hidden>
              {boxed.map((o, i) => (
                <rect key={i} x={o.bbox![0]} y={o.bbox![1]} width={o.bbox![2]} height={o.bbox![3]} fill="none" stroke={ORANGE} strokeWidth={0.006} />
              ))}
            </svg>
          )}
        </div>
      ) : (
        <p className="rounded-md border border-dashed p-3 text-xs text-muted-foreground">The picture itself is not shown here. What the AI said it appears to show is listed below.</p>
      )}
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={boxes} onChange={(e) => setBoxes(e.target.checked)} />
        Show AI observations
      </label>
      {boxes && (
        <ul className="list-disc space-y-1 pl-5 text-sm">
          {d.observations.map((o, i) => (
            <li key={i}>{o.text}</li>
          ))}
        </ul>
      )}
      <table className="w-full text-left text-xs">
        <caption className="sr-only">Checklist for this image. Each item is answered or marked cannot determine.</caption>
        <thead className="text-muted-foreground">
          <tr><th className="py-1 pr-2 font-medium">Item</th><th className="py-1 pr-2 font-medium">Answer</th><th className="py-1 font-medium">Agrees with report</th></tr>
        </thead>
        <tbody>
          {d.checklist.map((c) => (
            <tr key={c.item} className="border-t">
              <td className="py-1 pr-2">{c.item}</td>
              <td className="py-1 pr-2">{c.answer}</td>
              <td className="py-1">{c.agrees_with_report === null || c.agrees_with_report === undefined ? "Not compared" : c.agrees_with_report ? "Yes" : "No"}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

/** Two photos over time with a slider that moves the dividing line. */
export function CompareSlider({ spec }: { spec: VizSpec }) {
  const d = parseData(Compare, spec);
  const { imageUrls } = useCaseReportCtx();
  const [pos, setPos] = useState(50);
  if (!d) return null;
  const before = imageUrls[d.before_doc];
  const after = imageUrls[d.after_doc];
  if (!before || !after) {
    return <p className="rounded-md border border-dashed p-3 text-xs text-muted-foreground">{spec.alt_text} The photos are in your documents.</p>;
  }
  return (
    <div className="max-w-md space-y-2" data-testid="viz-compare-slider">
      <div className="relative overflow-hidden rounded-lg border">
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={after} alt="Later photo" className="block w-full" />
        <div className="absolute inset-y-0 left-0 overflow-hidden" style={{ width: `${pos}%` }}>
          {/* eslint-disable-next-line @next/next/no-img-element */}
          <img src={before} alt="Earlier photo" className="block h-full w-auto max-w-none" style={{ width: `${(100 / Math.max(pos, 1)) * 100}%` }} />
        </div>
      </div>
      <input type="range" min={0} max={100} value={pos} onChange={(e) => setPos(Number(e.target.value))} aria-label="Move between the earlier and the later photo" className="w-full" />
    </div>
  );
}
