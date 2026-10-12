import type { EChartsCoreOption } from "echarts/core";
import type { VizSpec } from "@/domain/case-report";
import type { Palette } from "./palette";
import { Bars, Donut, Gantt, Points, RangeRows, Swimlane, parseData } from "./viz-data";

/**
 * Pure builders: a chart spec (chosen by the backend from the shape of the data) in, an ECharts option out. Every
 * clickable element carries `ids` (the entities behind it) for cross-filtering. `dim` says which ids are filtered out.
 */
export type Dim = (ids: readonly string[]) => boolean;
export const never: Dim = () => false;

const day = (iso: string) => Date.parse(`${iso}T00:00:00Z`);
const base = (p: Palette) => ({
  textStyle: { color: p.text, fontFamily: "inherit", fontSize: 12 },
  animation: true,
  animationDuration: 400,
  animationEasing: "cubicOut" as const,
  tooltip: {
    trigger: "item" as const,
    confine: true,
    backgroundColor: p.raised,
    borderColor: p.grid,
    textStyle: { color: p.text, fontSize: 13 },
    extraCssText: "border-radius:12px;box-shadow:0 8px 32px rgba(0,0,0,0.25);",
  },
});
const fade = (dimmed: boolean) => (dimmed ? 0.22 : 1);

export interface RangeResult {
  option: EChartsCoreOption;
  /** Results that carry no printed range: they are listed in words, never drawn as if they were normal. */
  unclassified: { id: string; name: string; value: string }[];
  rows: number;
}

/** Lab values against their normal range. Each row is scaled so its own normal range is the shaded band. */
export function rangeBarsOption(spec: VizSpec, p: Palette, dim: Dim = never): RangeResult | null {
  const d = parseData(RangeRows, spec);
  if (!d) return null;
  const drawn = d.rows.filter((r) => r.value !== null && r.low !== null && r.high !== null && (r.high as number) > (r.low as number));
  const unclassified = d.rows
    .filter((r) => !drawn.includes(r))
    .map((r) => ({ id: r.id, name: r.name, value: `${r.value ?? ""} ${r.unit ?? ""}`.trim() }));
  if (!drawn.length) return null;
  const names = drawn.map((r) => r.name).reverse();
  const data = drawn
    .map((r, i) => {
      const lo = r.low as number;
      const hi = r.high as number;
      const norm = Math.max(-0.9, Math.min(1.9, ((r.value as number) - lo) / (hi - lo)));
      const out = r.status === "low" || r.status === "high";
      return {
        value: [norm, drawn.length - 1 - i],
        ids: [r.id],
        name: r.name,
        symbol: out ? "triangle" : "circle",
        symbolSize: out ? 16 : 12,
        itemStyle: { color: out ? p.attention : p.ok, opacity: fade(dim([r.id])) },
        tip: `${r.name}: ${r.value} ${r.unit ?? ""} (normal ${lo}-${hi}) ${out ? (r.status === "low" ? "below normal" : "above normal") : "normal"}`,
      };
    })
    .reverse();
  const option: EChartsCoreOption = {
    ...base(p),
    grid: { left: 118, right: 16, top: 12, bottom: 30 },
    xAxis: {
      type: "value",
      min: -0.8,
      max: 1.8,
      interval: 1,
      axisLabel: { color: p.faint, formatter: (v: number) => (v === 0 ? "low end" : v === 1 ? "high end" : "") },
      splitLine: { show: false },
      axisLine: { lineStyle: { color: p.grid } },
    },
    yAxis: { type: "category", data: names, axisLabel: { color: p.text, width: 104, overflow: "truncate" }, axisLine: { show: false }, axisTick: { show: false } },
    series: [
      {
        type: "scatter",
        data,
        tooltip: { formatter: (a: { data: { tip: string } }) => a.data.tip },
        markArea: { silent: true, itemStyle: { color: p.band }, data: [[{ xAxis: 0 }, { xAxis: 1 }]] },
        emphasis: { scale: 1.3 },
      },
    ],
  };
  return { option, unclassified, rows: drawn.length };
}

/** A value changing over time. A normal-range band is drawn only when the report printed one. */
export function lineOption(spec: VizSpec, p: Palette, dim: Dim = never, yMin?: number, yMax?: number): EChartsCoreOption | null {
  const d = parseData(Points, spec);
  if (!d || d.points.length < 3) return null; // fewer than three dated points is not a trend
  const pts = [...d.points].sort((a, b) => a.date.localeCompare(b.date));
  const band = spec.reference_band;
  return {
    ...base(p),
    grid: { left: 8, right: 20, top: 24, bottom: 24, containLabel: true },
    xAxis: { type: "time", axisLabel: { color: p.faint, hideOverlap: true }, axisLine: { lineStyle: { color: p.grid } }, splitLine: { show: false } },
    yAxis: { type: "value", min: yMin, max: yMax, scale: yMin === undefined, name: spec.unit ?? "", nameTextStyle: { color: p.muted }, axisLabel: { color: p.faint }, splitLine: { lineStyle: { color: p.grid, opacity: 0.5 } } },
    series: [
      {
        type: "line",
        smooth: 0.2,
        lineStyle: { color: p.accent, width: 2.5 },
        areaStyle: undefined,
        data: pts.map((q) => {
          const out = q.status === "low" || q.status === "high";
          return {
            value: [day(q.date), q.value],
            ids: [q.id],
            name: q.date,
            symbol: out ? "triangle" : "circle",
            symbolSize: out ? 14 : 10,
            itemStyle: { color: out ? p.attention : p.accent, opacity: fade(dim([q.id])) },
          };
        }),
        label: { show: true, position: "top", color: p.text, fontSize: 12 },
        tooltip: { formatter: (a: { data: { name: string; value: number[] } }) => `${a.data.name}: ${a.data.value[1]} ${spec.unit ?? ""}` },
        markArea: band ? { silent: true, itemStyle: { color: p.band }, data: [[{ yAxis: band[0] }, { yAxis: band[1] }]] } : undefined,
      },
    ],
  };
}

/** A few values side by side (for example 3 views in the report and 2 in the picture). */
export function barsOption(spec: VizSpec, p: Palette, dim: Dim = never): EChartsCoreOption | null {
  const d = parseData(Bars, spec);
  if (!d || d.bars.length < 2) return null;
  return {
    ...base(p),
    grid: { left: 8, right: 12, top: 28, bottom: 8, containLabel: true },
    xAxis: { type: "category", data: d.bars.map((b) => b.label), axisLabel: { color: p.text, interval: 0, width: 90, overflow: "break" }, axisLine: { lineStyle: { color: p.grid } }, axisTick: { show: false } },
    yAxis: { type: "value", minInterval: 1, axisLabel: { color: p.faint }, splitLine: { lineStyle: { color: p.grid, opacity: 0.5 } } },
    series: [
      {
        type: "bar",
        barMaxWidth: 56,
        data: d.bars.map((b, i) => ({
          value: b.value,
          ids: b.entity_ids,
          name: b.label,
          itemStyle: { color: i === 0 ? p.accent : p.info, opacity: fade(dim(b.entity_ids)), borderRadius: [6, 6, 0, 0] },
        })),
        label: { show: true, position: "top", color: p.text, fontWeight: 600 },
        tooltip: { formatter: (a: { name: string; value: number }) => `${a.name}: ${a.value}${d.unit ? ` ${d.unit}` : ""}` },
      },
    ],
  };
}

/** Parts of a whole. Only drawn when the backend found at least two parts. */
export function donutOption(spec: VizSpec, p: Palette, dim: Dim = never): EChartsCoreOption | null {
  const d = parseData(Donut, spec);
  if (!d || d.parts.length < 2) return null;
  const color = (s: string) => (s === "normal" ? p.ok : s === "low" || s === "high" ? p.attention : p.neutral);
  return {
    ...base(p),
    series: [
      {
        type: "pie",
        radius: ["52%", "78%"],
        center: ["50%", "52%"],
        avoidLabelOverlap: true,
        itemStyle: { borderColor: p.surface, borderWidth: 3, borderRadius: 6 },
        label: { color: p.text, formatter: "{b}\n{c}" },
        labelLine: { lineStyle: { color: p.grid } },
        data: d.parts.map((x) => ({
          value: x.count,
          name: x.label,
          ids: x.entity_ids,
          itemStyle: { color: color(x.status), opacity: fade(dim(x.entity_ids)) },
        })),
        tooltip: { formatter: (a: { name: string; value: number; percent: number }) => `${a.name}: ${a.value} (${a.percent}%)` },
        emphasis: { scale: true, scaleSize: 6 },
      },
    ],
  };
}

/** The case history on lanes. A date that conflicts with another record is a diamond; an estimate is hollow. */
export function timelineOption(spec: VizSpec, p: Palette, dim: Dim = never): EChartsCoreOption | null {
  const d = parseData(Swimlane, spec);
  if (!d || d.items.length < 3) return null;
  return {
    ...base(p),
    grid: { left: 112, right: 24, top: 12, bottom: 28 },
    xAxis: { type: "time", axisLabel: { color: p.faint, hideOverlap: true }, axisLine: { lineStyle: { color: p.grid } }, splitLine: { show: false } },
    yAxis: { type: "category", data: d.lanes, axisLabel: { color: p.text, width: 100, overflow: "truncate" }, axisLine: { show: false }, axisTick: { show: false }, splitLine: { show: true, lineStyle: { color: p.grid, opacity: 0.5 } } },
    series: [
      {
        type: "scatter",
        data: d.items.map((i) => ({
          value: [day(i.date), d.lanes.indexOf(i.lane)],
          ids: [i.id],
          name: i.label,
          symbol: i.conflict ? "diamond" : i.precision === "approx" ? "emptyCircle" : "circle",
          symbolSize: i.conflict ? 18 : 13,
          itemStyle: { color: i.conflict ? p.attention : p.accent, opacity: fade(dim([i.id])) },
          tip: `${i.date}: ${i.label}${i.precision === "approx" ? " (estimated)" : ""}${i.conflict ? " - this date conflicts with another record" : ""}`,
        })),
        tooltip: { formatter: (a: { data: { tip: string } }) => a.data.tip },
        emphasis: { scale: 1.4 },
      },
    ],
  };
}

/** Medicine courses as horizontal bars. */
export function ganttOption(spec: VizSpec, p: Palette, dim: Dim = never): EChartsCoreOption | null {
  const d = parseData(Gantt, spec);
  const rows = d?.rows.filter((r) => r.start) ?? [];
  if (!d || !rows.length) return null;
  const end = Math.max(...rows.map((r) => (r.end ? day(r.end) : day(r.start as string) + 14 * 86_400_000)));
  return {
    ...base(p),
    grid: { left: 8, right: 16, top: 12, bottom: 28, containLabel: true },
    xAxis: { type: "time", axisLabel: { color: p.faint, hideOverlap: true }, splitLine: { show: false } },
    yAxis: { type: "category", data: rows.map((r) => r.name), inverse: true, axisLabel: { color: p.text }, axisLine: { show: false }, axisTick: { show: false } },
    series: [
      {
        type: "custom",
        renderItem: (_params: unknown, api: { value: (i: number) => number; coord: (v: number[]) => number[]; size: (v: number[]) => number[]; style: () => object }) => {
          const s = api.coord([api.value(1), api.value(0)]);
          const e = api.coord([api.value(2), api.value(0)]);
          return { type: "rect", shape: { x: s[0], y: s[1] - 8, width: Math.max(e[0] - s[0], 4), height: 16, r: 4 }, style: api.style() };
        },
        data: rows.map((r, i) => ({
          value: [i, day(r.start as string), r.end ? day(r.end) : end],
          ids: [r.id],
          name: r.name,
          itemStyle: { color: p.accent, opacity: fade(dim([r.id])) },
        })),
        tooltip: { formatter: (a: { name: string }) => a.name },
      },
    ],
  };
}
