"use client";

import { useMemo } from "react";
import { CheckCircle2, CircleSlash, AlertTriangle } from "lucide-react";
import type { VizSpec } from "@/domain/case-report";
import { BodyMap } from "./body-map";
import { barsOption, donutOption, ganttOption, lineOption, rangeBarsOption, timelineOption, type Dim } from "./chart-options";
import { EChart } from "./echart";
import { useDashboard } from "./filter";
import { ImageViewer } from "./image-viewer";
import { usePalette } from "./palette";
import { ui } from "./ui-text";
import { Cards, Checklist, parseData } from "./viz-data";

const TALL: Partial<Record<VizSpec["type"], number>> = { swimlane_timeline: 260, range_bullets: 0, donut: 260, bar_compare: 230, trend_line: 240, symptom_line: 240, med_gantt: 200 };

/** One chart (or list) from a chart spec. The backend chose the type from the shape of the data; this only draws it. */
export function VisualCard({ spec }: { spec: VizSpec }) {
  const { lang, select, matches } = useDashboard();
  const p = usePalette();
  const { selectionKey, dim } = useDim();
  const title = lang === "en" ? spec.title : (spec.i18n[lang]?.title ?? spec.title);
  const takeaway = lang === "en" ? spec.takeaway : (spec.i18n[lang]?.takeaway ?? spec.takeaway);

  const built = useMemo(() => {
    switch (spec.type) {
      case "range_bullets":
        return { kind: "range" as const, r: rangeBarsOption(spec, p, dim) };
      case "trend_line":
        return { kind: "chart" as const, option: lineOption(spec, p, dim) };
      case "symptom_line":
        return { kind: "chart" as const, option: lineOption(spec, p, dim, 0, 10) };
      case "bar_compare":
        return { kind: "chart" as const, option: barsOption(spec, p, dim) };
      case "donut":
        return { kind: "chart" as const, option: donutOption(spec, p, dim) };
      case "swimlane_timeline":
        return { kind: "chart" as const, option: timelineOption(spec, p, dim) };
      case "med_gantt":
        return { kind: "chart" as const, option: ganttOption(spec, p, dim) };
      default:
        return { kind: "other" as const };
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [spec, p, selectionKey]);

  let body: React.ReactNode = null;
  if (built.kind === "range" && built.r) {
    body = (
      <>
        <EChart option={built.r.option} height={Math.max(120, built.r.rows * 44 + 50)} ariaLabel={spec.alt_text} onSelect={select} />
        {built.r.unclassified.length > 0 && (
          <ul className="mt-2 space-y-1 text-sm text-muted-foreground">
            {built.r.unclassified.map((u) => (
              <li key={u.id}>
                <button type="button" onClick={() => select(u.name, [u.id])} className="text-left hover:underline">
                  <CircleSlash aria-hidden className="mr-1 inline size-4 align-text-bottom" />
                  <span className="font-medium text-foreground">{u.name}</span> {u.value}: {ui(lang, "cannotJudge")}
                </button>
              </li>
            ))}
          </ul>
        )}
      </>
    );
  } else if (built.kind === "chart" && built.option) {
    body = <EChart option={built.option} height={TALL[spec.type] ?? 240} ariaLabel={spec.alt_text} onSelect={select} />;
  } else if (spec.type === "body_map") {
    body = <BodyMap spec={spec} />;
  } else if (spec.type === "image_viewer") {
    body = <ImageViewer spec={spec} />;
  } else if (spec.type === "conflict_cards") {
    body = <ConflictList spec={spec} />;
  } else if (spec.type === "status_checklist") {
    body = <ChecklistList spec={spec} />;
  } else if (built.kind !== "other") {
    return null; // the data did not fit this chart: nothing is drawn rather than a wrong chart
  }
  if (!body) return null;
  const dimmed = !matches(spec.series.flatMap((s) => s.entity_ids));
  return (
    <figure className={`rounded-2xl border bg-card p-4 transition-opacity duration-300 ${dimmed ? "opacity-60" : ""}`} data-testid={`viz-${spec.type}`}>
      <figcaption className="mb-2">
        <span className="block font-medium text-ink">{title}</span>
        <span className="block text-sm text-muted-foreground">{takeaway}</span>
      </figcaption>
      {body}
      <details className="mt-2 text-xs text-muted-foreground">
        <summary className="cursor-pointer">{ui(lang, "textVersion")}</summary>
        <p className="mt-1">{spec.alt_text}</p>
      </details>
    </figure>
  );
}

/** The ids filtered out right now, as a stable function plus a key that changes with the selection. */
function useDim(): { selectionKey: string; dim: Dim } {
  const { selection } = useDashboard();
  const selectionKey = selection ? [...selection.ids].sort().join(",") : "";
  const dim: Dim = (ids) => !!selection && !ids.some((i) => selection.ids.has(i));
  return { selectionKey, dim };
}

function ConflictList({ spec }: { spec: VizSpec }) {
  const { select, matches, report, lang } = useDashboard();
  const d = parseData(Cards, spec);
  if (!d) return null;
  return (
    <ul className="space-y-2" data-testid="viz-conflict-cards">
      {d.cards.map((c) => {
        const alert = report.alerts.find((a) => (a.evidence as string[])[0] === c.id);
        const text = alert ? (lang === "en" ? alert.text.simple : alert.text[lang]) : c.text;
        const calm = c.severity === "info" || c.severity === "low";
        return (
          <li key={c.id}>
            <button
              type="button"
              onClick={() => select(text.slice(0, 40), [c.id, ...((alert?.evidence as string[]) ?? [])])}
              className={`w-full rounded-xl border-l-4 bg-muted/40 p-3 text-left transition-opacity hover:bg-muted ${matches([c.id]) ? "" : "opacity-40"}`}
              style={{ borderLeftColor: calm ? "var(--missing)" : "#D55E00" }}
            >
              <span className="flex items-start gap-2 text-sm">
                <AlertTriangle aria-hidden className="mt-0.5 size-4 shrink-0" style={{ color: calm ? "var(--missing)" : "#D55E00" }} />
                <span>{text}</span>
              </span>
              {c.side_by_side.length > 0 && (
                <span className="mt-2 grid grid-cols-2 gap-2 text-xs">
                  {c.side_by_side.map(([where, says]) => (
                    <span key={where} className="rounded-lg border bg-background p-2">
                      <span className="block font-medium">{where}</span>
                      <span className="text-muted-foreground">{says}</span>
                    </span>
                  ))}
                </span>
              )}
            </button>
          </li>
        );
      })}
    </ul>
  );
}

function ChecklistList({ spec }: { spec: VizSpec }) {
  const { lang, select, matches } = useDashboard();
  const d = parseData(Checklist, spec);
  if (!d) return null;
  return (
    <ul className="divide-y rounded-xl border" data-testid="viz-status-checklist">
      {d.rows.map((r) => {
        const found = r.status === "in records";
        return (
          <li key={r.id} className={matches([r.id]) ? "" : "opacity-40"}>
            <button type="button" onClick={() => select(r.item.slice(0, 40), [r.id])} className="flex w-full items-start gap-3 p-3 text-left text-sm hover:bg-muted/50">
              {found ? <CheckCircle2 aria-hidden className="mt-0.5 size-4 shrink-0 text-[var(--fact)]" /> : <CircleSlash aria-hidden className="mt-0.5 size-4 shrink-0 text-[var(--uncertain)]" />}
              <span className="flex-1">
                {r.item}
                {r.why && <span className="block text-xs text-muted-foreground">{r.why}</span>}
              </span>
              <span className="shrink-0 text-xs font-medium">{found ? ui(lang, "inRecords") : ui(lang, "notFound")}</span>
            </button>
          </li>
        );
      })}
    </ul>
  );
}
