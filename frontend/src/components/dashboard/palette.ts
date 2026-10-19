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
  /** The Agent Jenny teal: single-series data. */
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
  text: "#eceff3",
  muted: "#b4bcc6",
  faint: "#7f8894",
  grid: "#2e3640",
  band: "rgba(76,195,138,0.12)",
  ok: "#4cc38a",
  attention: "#f07167",
  accent: "#2ec4b6",
  info: "#7fa7e8",
  watch: "#e5b454",
  neutral: "#7f8894",
  surface: "#1b2027",
  raised: "#232a33",
  series: ["#2ec4b6", "#7fa7e8", "#e5b454", "#c792ea", "#4cc38a", "#f07167"],
};
export const LIGHT: Palette = {
  text: "#14171c",
  muted: "#4f5864",
  faint: "#848d99",
  grid: "#dde2e8",
  band: "rgba(30,138,87,0.12)",
  ok: "#1e8a57",
  attention: "#c2392f",
  accent: "#0e7c72",
  info: "#2f5db0",
  watch: "#a86e05",
  neutral: "#848d99",
  surface: "#ffffff",
  raised: "#eef1f4",
  series: ["#0e7c72", "#2f5db0", "#a86e05", "#7a4fb5", "#1e8a57", "#c2392f"],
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
