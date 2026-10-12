"use client";

import { useEffect, useRef } from "react";
import { useReducedMotion } from "framer-motion";
import * as echarts from "echarts/core";
import type { EChartsCoreOption } from "echarts/core";
import { BarChart, CustomChart, LineChart, PieChart, ScatterChart } from "echarts/charts";
import { AriaComponent, GridComponent, MarkAreaComponent, TooltipComponent } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";

echarts.use([BarChart, CustomChart, LineChart, PieChart, ScatterChart, AriaComponent, GridComponent, MarkAreaComponent, TooltipComponent, SVGRenderer]);

interface Clicked {
  name?: string;
  data?: { ids?: string[]; name?: string };
}

/**
 * One Apache ECharts chart (SVG renderer, so it is sharp on every screen and follows the theme). It resizes with its
 * box, animates smoothly unless the person asked for reduced motion, and reports a click on an element together with
 * the ids of the entities behind it, for cross-filtering.
 */
export function EChart({
  option,
  height = 240,
  ariaLabel,
  onSelect,
}: {
  option: EChartsCoreOption;
  height?: number;
  ariaLabel: string;
  onSelect?: (label: string, ids: string[]) => void;
}) {
  const box = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);
  const reduced = useReducedMotion();
  const pick = useRef(onSelect);
  pick.current = onSelect;

  useEffect(() => {
    if (!box.current) return;
    const c = echarts.init(box.current, undefined, { renderer: "svg" });
    chart.current = c;
    c.on("click", (e) => {
      const p = e as unknown as Clicked;
      const ids = p.data?.ids;
      if (ids?.length) pick.current?.(p.data?.name ?? p.name ?? ids[0], ids);
    });
    const ro = new ResizeObserver(() => c.resize());
    ro.observe(box.current);
    return () => {
      ro.disconnect();
      c.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    chart.current?.setOption({ ...option, animation: !reduced && option.animation !== false, aria: { enabled: true } }, true);
  }, [option, reduced]);

  return <div ref={box} role="img" aria-label={ariaLabel} style={{ height, width: "100%" }} className="touch-pan-y" />;
}
