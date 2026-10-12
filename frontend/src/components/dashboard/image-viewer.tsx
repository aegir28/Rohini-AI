"use client";

import { useEffect, useRef, useState } from "react";
import { Minus, Plus, RotateCcw } from "lucide-react";
import { api } from "@/lib/api";
import type { VizSpec } from "@/domain/case-report";
import { useDashboard } from "./filter";
import { ImageData, parseData } from "./viz-data";

const MIN = 1;
const MAX = 6;

/**
 * An X-ray or photo with zoom (buttons, slider, wheel, pinch) and drag to pan. AI observations are listed under it and
 * boxes are drawn only when the report carries one for an observation. The picture comes from a short-lived signed
 * address fetched when the viewer opens; when there is none (the demo has no stored pictures), the observations are
 * still shown in words. Every observation is an AI observation that needs a clinician to confirm it.
 */
export function ImageViewer({ spec }: { spec: VizSpec }) {
  const d = parseData(ImageData, spec);
  const { caseId, imageUrls } = useDashboard();
  const [url, setUrl] = useState<string | null>(null);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [boxes, setBoxes] = useState(true);
  const [retried, setRetried] = useState(false);
  const drag = useRef<{ x: number; y: number; px: number; py: number } | null>(null);
  const pointers = useRef(new Map<number, { x: number; y: number }>());
  const pinch = useRef<{ dist: number; zoom: number } | null>(null);
  const docId = d?.doc_id ?? null;

  useEffect(() => {
    let alive = true;
    if (!docId) return;
    if (imageUrls[docId]) {
      setUrl(imageUrls[docId]);
      return;
    }
    api
      .getDocumentViewUrl(caseId, docId)
      .then((u) => alive && setUrl(u))
      .catch(() => alive && setUrl(null));
    return () => {
      alive = false;
    };
  }, [caseId, docId, imageUrls]);

  if (!d) return null;
  const clamp = (z: number) => Math.min(MAX, Math.max(MIN, z));
  const reset = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  };
  const boxed = d.observations.filter((o) => o.bbox && o.bbox.length === 4);

  return (
    <div className="space-y-3" data-testid="viz-image-viewer">
      {url ? (
        <div className="space-y-2">
          <div
            className="relative aspect-[4/3] max-w-xl touch-none select-none overflow-hidden rounded-xl bg-[#14171c]"
            onWheel={(e) => setZoom((z) => clamp(z - e.deltaY * 0.002))}
            onPointerDown={(e) => {
              e.currentTarget.setPointerCapture(e.pointerId);
              pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
              if (pointers.current.size === 1) drag.current = { x: e.clientX, y: e.clientY, px: pan.x, py: pan.y };
              if (pointers.current.size === 2) {
                const [a, b] = [...pointers.current.values()];
                pinch.current = { dist: Math.hypot(a.x - b.x, a.y - b.y), zoom };
              }
            }}
            onPointerMove={(e) => {
              if (!pointers.current.has(e.pointerId)) return;
              pointers.current.set(e.pointerId, { x: e.clientX, y: e.clientY });
              if (pointers.current.size === 2 && pinch.current) {
                const [a, b] = [...pointers.current.values()];
                setZoom(clamp((pinch.current.zoom * Math.hypot(a.x - b.x, a.y - b.y)) / pinch.current.dist));
              } else if (drag.current && zoom > 1) {
                setPan({ x: drag.current.px + e.clientX - drag.current.x, y: drag.current.py + e.clientY - drag.current.y });
              }
            }}
            onPointerUp={(e) => {
              pointers.current.delete(e.pointerId);
              drag.current = null;
              pinch.current = null;
            }}
          >
            <div className="absolute inset-0" style={{ transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`, transformOrigin: "center" }}>
              {/* eslint-disable-next-line @next/next/no-img-element */}
              <img
                src={url}
                alt={spec.alt_text}
                draggable={false}
                className="size-full object-contain"
                onError={() => {
                  // the short-lived address may have expired: ask for a fresh one once, then fall back to words
                  if (retried || !docId) return setUrl(null);
                  setRetried(true);
                  api.getDocumentViewUrl(caseId, docId).then(setUrl).catch(() => setUrl(null));
                }}
              />
              {boxes && (
                <svg viewBox="0 0 1 1" preserveAspectRatio="none" className="pointer-events-none absolute inset-0 size-full" aria-hidden>
                  {boxed.map((o, i) => (
                    <rect key={i} x={o.bbox![0]} y={o.bbox![1]} width={o.bbox![2]} height={o.bbox![3]} fill="none" stroke="var(--alert)" strokeWidth={0.006} vectorEffect="non-scaling-stroke" />
                  ))}
                </svg>
              )}
            </div>
          </div>
          <div className="flex max-w-xl items-center gap-2">
            <button type="button" aria-label="Zoom out" onClick={() => setZoom((z) => clamp(z - 0.5))} className="grid size-11 place-items-center rounded-full border border-foreground/40 hover:bg-foreground/5"><Minus aria-hidden className="size-4" /></button>
            <input type="range" min={MIN} max={MAX} step={0.1} value={zoom} onChange={(e) => setZoom(Number(e.target.value))} aria-label="Zoom" className="flex-1" />
            <button type="button" aria-label="Zoom in" onClick={() => setZoom((z) => clamp(z + 0.5))} className="grid size-11 place-items-center rounded-full border border-foreground/40 hover:bg-foreground/5"><Plus aria-hidden className="size-4" /></button>
            <button type="button" aria-label="Reset zoom" onClick={reset} className="grid size-11 place-items-center rounded-full border border-foreground/40 hover:bg-foreground/5"><RotateCcw aria-hidden className="size-4" /></button>
          </div>
        </div>
      ) : (
        <p className="rounded-lg border border-dashed p-3 text-sm text-muted-foreground">Your picture could not be shown here. What the AI said it appears to show is below.</p>
      )}
      <label className="flex items-center gap-2 text-sm">
        <input type="checkbox" checked={boxes} onChange={(e) => setBoxes(e.target.checked)} /> Show AI observations
      </label>
      {boxes && (
        <ul className="list-disc space-y-1 pl-5 text-base" data-testid="image-observations">
          {d.observations.map((o, i) => (
            <li key={i}>{o.text}</li>
          ))}
        </ul>
      )}
    </div>
  );
}
