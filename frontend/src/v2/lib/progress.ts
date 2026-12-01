import { STAGE_CODES } from "./constants";
import type { ProgressFeed } from "./schemas";

/**
 * Everything the analysis screen shows is derived from the persisted progress EVENTS, never from a timer:
 * the stage is the furthest event received, the percentage comes from that stage (or the server's own figure), and
 * "slow" is measured from the time of the last event.
 */
export function highestStageIndex(feed: Pick<ProgressFeed, "events">): number {
  let hi = -1;
  for (const e of feed.events) hi = Math.max(hi, STAGE_CODES.indexOf(e.stage));
  return hi;
}

export function percentFromFeed(feed: ProgressFeed): number {
  if (feed.state === "complete" || feed.state === "partial") return 100;
  if (feed.percent !== null) return Math.round(feed.percent);
  const hi = highestStageIndex(feed);
  return hi < 0 ? 0 : Math.round(((hi + 1) / STAGE_CODES.length) * 100);
}

export type View = "running" | "stalled" | "partial-warning" | "failed" | "done";

export function viewOf(feed: ProgressFeed | null, o: { pollFailures: number }): View {
  if (!feed) return o.pollFailures >= 2 ? "stalled" : "running";
  if (feed.state === "failed") return "failed";
  if (feed.state === "complete" || feed.state === "partial") return "done";
  if (o.pollFailures >= 2) return "stalled";
  return feed.notice === "partial" ? "partial-warning" : "running";
}

/** Seconds since the last event; a running job with no news for a while gets the "you don't need to wait" message. */
export function secondsSinceLastEvent(feed: ProgressFeed, now: number): number {
  const last = feed.events[feed.events.length - 1];
  return last ? Math.max(0, Math.floor((now - Date.parse(last.at)) / 1000)) : 0;
}
export const SLOW_AFTER_SECONDS = 12;
