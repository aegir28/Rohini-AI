"use client";

import { useEffect, useState } from "react";

/**
 * Chart colours for both themes (Okabe-Ito, colour-blind safe). Orange marks "outside the normal range" or "records
 * disagree"; blue marks the rest. Colour is never the only signal: out-of-range points are also a different shape.
 */
export interface Palette {
  text: string;
  muted: string;
  /** Axis labels. */
  faint: string;
  grid: string;
  /** The normal range: the "ok" colour at 12% opacity. */
  band: string;
  /** Normal / done. */
  ok: string;
  /** Out of range, a conflict: the "alert" colour. */
  attention: string;
  /** The Rohini AI teal: single-series data. */
  accent: string;
  info: string;
  watch: string;
  neutral: string;
  /** Card surface (tooltips use the raised one). */
  surface: string;
  raised: string;
  /** Multi-series colours, only for categories that must be told apart. */
  series: string[];
}

export const DARK: Palette = {
  text: "#f4f7f6",
  muted: "#9aa8a5",
  faint: "#9aa8a5",
  grid: "#2a3432",
  band: "rgba(76,195,138,0.12)",
  ok: "#4cc38a",
  attention: "#ffb39a",
  accent: "#2ec4b6",
  info: "#7fa7e8",
  watch: "#e5b454",
  neutral: "#7f8894",
  surface: "#132b2a",
  raised: "#222c2a",
  series: ["#2ec4b6", "#7fa7e8", "#e5b454", "#c792ea", "#4cc38a", "#ffb39a"],
};
export const LIGHT: Palette = {
  text: "#0e2523",
  muted: "#5b6866",
  faint: "#5b6866",
  grid: "#d9e0de",
  band: "rgba(30,138,87,0.12)",
  ok: "#1e8a57",
  attention: "#8e2f12",
  accent: "#0e7c74",
  info: "#2f5db0",
  watch: "#a86e05",
  neutral: "#848d99",
  surface: "#ffffff",
  raised: "#eef2f1",
  series: ["#0e7c74", "#2f5db0", "#a86e05", "#7a4fb5", "#1e8a57", "#8e2f12"],
};

export function isDarkNow(): boolean {
  return typeof document !== "undefined" && document.documentElement.classList.contains("dark");
}

/** The palette for the theme that is on screen right now, updated when the theme changes. */
export function usePalette(): Palette {
  const [dark, setDark] = useState(true);
  useEffect(() => {
    setDark(isDarkNow());
    const obs = new MutationObserver(() => setDark(isDarkNow()));
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => obs.disconnect();
  }, []);
  return dark ? DARK : LIGHT;
}
