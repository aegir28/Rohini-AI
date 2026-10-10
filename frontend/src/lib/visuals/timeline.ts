import type { TimelineData } from "@/domain/types";

/** Positions for the journey timeline strip. The date axis is proportional; nothing is placed without a date. */
export interface TimelinePoint {
  id: string;
  title: string;
  date: string;
  precision: "day" | "month" | "approx";
  conflict: boolean;
  /** 0..1 along the axis. */
  x: number;
}

export interface TimelineModel {
  points: TimelinePoint[];
  from?: string;
  to?: string;
  gaps: number;
}

const ms = (iso: string) => Date.parse(iso.length === 7 ? `${iso}-01` : iso);

export function buildTimelineModel(data: TimelineData): TimelineModel {
  const dated = data.events
    .map((e) => ({ e, t: ms(e.date) }))
    .filter((x) => Number.isFinite(x.t))
    .sort((a, b) => a.t - b.t);
  if (!dated.length) return { points: [], gaps: data.gaps.length };
  const min = dated[0].t;
  const span = dated[dated.length - 1].t - min;
  return {
    points: dated.map(({ e, t }) => ({
      id: e.id,
      title: e.title,
      date: e.date,
      precision: e.precision,
      conflict: !!e.conflict,
      x: span === 0 ? 0.5 : (t - min) / span,
    })),
    from: dated[0].e.date,
    to: dated[dated.length - 1].e.date,
    gaps: data.gaps.length,
  };
}
