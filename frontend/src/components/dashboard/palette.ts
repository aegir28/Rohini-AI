"use client";

import { useEffect, useState } from "react";

/**
 * Chart colours for both themes (Okabe-Ito, colour-blind safe). Orange marks "outside the normal range" or "records
 * disagree"; blue marks the rest. Colour is never the only signal: out-of-range points are also a different shape.
 */
export interface Palette {
  text: string;
  muted: string;
  grid: string;
  band: string;
  ok: string;
  attention: string;
  neutral: string;
  surface: string;
}

export const LIGHT: Palette = {
  text: "#1f2f36",
  muted: "#5b6b72",
  grid: "#d9dede",
  band: "#cfe3f3",
  ok: "#0072B2",
  attention: "#D55E00",
  neutral: "#8a979c",
  surface: "#ffffff",
};
export const DARK: Palette = {
  text: "#e8ecec",
  muted: "#9fb0b6",
  grid: "#3a4a52",
  band: "#27445a",
  ok: "#56B4E9",
  attention: "#F0A04B",
  neutral: "#8fa0a6",
  surface: "#1c2f38",
};

export function isDarkNow(): boolean {
  return typeof document !== "undefined" && document.documentElement.classList.contains("dark");
}

/** The palette for the theme that is on screen right now, updated when the theme changes. */
export function usePalette(): Palette {
  const [dark, setDark] = useState(false);
  useEffect(() => {
    setDark(isDarkNow());
    const obs = new MutationObserver(() => setDark(isDarkNow()));
    obs.observe(document.documentElement, { attributes: true, attributeFilter: ["class"] });
    return () => obs.disconnect();
  }, []);
  return dark ? DARK : LIGHT;
}
