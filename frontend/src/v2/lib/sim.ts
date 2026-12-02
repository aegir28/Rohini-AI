import { effectiveApiMode } from "@/lib/environment";
import { local } from "./storage";

/**
 * Demo-only switch for the unhappy paths of the in-browser backend: open any page with `?sim=slow|network|partial|fail`
 * (or `?sim=normal` to clear it) before pressing Send. It does nothing when the live API is in use.
 */
export type Sim = "normal" | "slow" | "network" | "partial" | "fail";
export const SIM_KEY = "rohini.v2.sim";
const SIMS = ["normal", "slow", "network", "partial", "fail"];

export function captureSimFromUrl(): void {
  if (effectiveApiMode() !== "mock" || typeof window === "undefined") return;
  const q = new URLSearchParams(window.location.search).get("sim");
  if (q && SIMS.includes(q)) local.set(SIM_KEY, q);
}
export function readSim(): Sim {
  const v = local.get(SIM_KEY);
  return v && SIMS.includes(v) ? (v as Sim) : "normal";
}
