"use client";

import { useEffect, useState } from "react";
import type { PersonTrends as Trends, TrendSeries } from "@/domain/types";
import { useUiLang } from "@/features/family/language";
import { api } from "@/lib/api";
import { tf } from "@/i18n/family-text";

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

/** One person's lab values across ALL their reports. Numbers and printed ranges only; never better/worse, never advice. */
export function PersonTrends({ personId }: { personId: string }) {
  const lang = useUiLang();
  const t = (key: string, vars?: Record<string, string | number>) => tf(key, vars, lang);
  const [state, setState] = useState<{ status: "loading" } | { status: "error" } | { status: "ok"; data: Trends }>({ status: "loading" });

  useEffect(() => {
    let live = true;
    void (async () => {
      try {
        const data = await api.getPersonTrends(personId);
        if (live) setState({ status: "ok", data });
      } catch {
        if (live) setState({ status: "error" });
      }
    })();
    return () => {
      live = false;
    };
  }, [personId]);

  if (state.status === "loading") return <p className="text-sm text-muted-foreground">{t("family.trends.loading")}</p>;
  if (state.status === "error") return <p role="alert" className="text-sm text-destructive">{t("family.trends.failed")}</p>;
  if (state.data.series.length === 0) return <p className="text-sm text-muted-foreground">{t("family.trends.empty")}</p>;
  return (
    <div className="space-y-4" data-testid="person-trends">
      <ul className="space-y-4">
        {state.data.series.map((s) => (
          <li key={`${s.name}-${s.unit ?? ""}`} className="space-y-1">
            <p className="font-medium">
              {s.name}
              {s.unit ? <span className="text-muted-foreground"> ({s.unit})</span> : null}
            </p>
            <Spark series={s} />
            {s.range?.low !== undefined && s.range?.high !== undefined && (
              <p className="text-xs text-muted-foreground">{t("family.trends.range", { low: s.range.low, high: s.range.high })}</p>
            )}
            <p className="text-sm">{s.summary}</p>
          </li>
        ))}
      </ul>
      <p className="text-xs text-muted-foreground">{t("family.trends.note")}</p>
    </div>
  );
}
