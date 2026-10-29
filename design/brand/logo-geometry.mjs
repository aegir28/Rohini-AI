// The Rohini AI logo as plain geometry, measured from design/rohini-logo-final.png (1672 x 941 artboard).
// Everything else (Android vector drawables, web SVGs, icons) is generated from this file by build-logo.mjs.
import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { dirname, join } from "node:path";

const here = dirname(fileURLToPath(import.meta.url));
export const TAGLINE = JSON.parse(readFileSync(join(here, "tagline-path.json"), "utf8")).d;

/** Colours, from the palette in the final artwork. */
export const COLORS = {
  dark: { line: "#F4F7F6", dot: "#F2B84B", ai: "#2EC4B6", tagline: "#C9D2D0" },
  light: { line: "#0E2523", dot: "#E39A1C", ai: "#0E7C74", tagline: "#27403D" },
  iconBackground: "#0B1A19", // the dark app icon
};

/**
 * The mark (the R with two dots), in its own box. Lines are round-capped strokes, dots are circles.
 * Box: 144 x 192. Source position: translate (915, 115).
 */
export const MARK = {
  box: [144, 192],
  strokeWidth: 9,
  line: "M20.5 15.5H105.5A30 30 0 0 1 105.5 75.5H39.9L117.3 170.4",
  dots: [
    [22, 61.6, 17],
    [123.4, 170.4, 17],
  ],
};

/**
 * The full wordmark with its tagline, in the artwork's own coordinates. `line` strokes are the light/dark ink, `ai` is
 * the teal "AI". Box (x, y, w, h) crops the artboard to the logo.
 */
export const LOGO = {
  box: [66, 122, 688, 176],
  strokeWidth: 7.3,
  line: [
    // R (top bar, bowl, lower bar, leg) running on into the base of the O
    "M82.3 144.2H186.4A21.05 21.05 0 0 1 186.4 186.3H141.8L192.5 227C201 233.2 205 237 216 237H257",
    // O, open on the right
    "M340 179.3A51.2 49.3 0 1 0 340 200.3",
    // H: stems and the bar that carries the two dots
    "M372 144.2V235.8",
    "M437 144.2V235.8",
    "M289 190.3H408.3",
    // I, N (stem and the long diagonal into its dot), I
    "M466 235.8V144.2L545.7 211.7",
    "M580 144.2V235.8",
  ],
  ai: ["M615 235.8L665 145.5L715 235.8", "M737 144.2V235.8"],
  dots: [
    [289, 190.3, 13],
    [408.3, 190.3, 13],
    [545.7, 211.7, 13],
    [124.3, 182.3, 13.5],
  ],
};
