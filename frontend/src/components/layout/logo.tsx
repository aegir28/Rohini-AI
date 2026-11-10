import Link from "next/link";
import { BRAND } from "@/config/brand";
import { cn } from "@/lib/utils";
import { LOGO, TAGLINE_PATH } from "./logo-geometry.generated";

/**
 * The Rohini AI logo, drawn from the same geometry as the Android vector drawables (design/brand/logo-geometry.mjs).
 * The colours come from the logo variables in globals.css (light and dark), and the drawing has no gradients, no ids,
 * no filter and no tint, so it always shows in its own colours and cannot fail to draw when another copy is hidden.
 */
const stroke = "fill-none stroke-logo-line [stroke-linecap:round] [stroke-linejoin:round]";
const strokeAi = "fill-none stroke-logo-ai [stroke-linecap:round] [stroke-linejoin:round]";

/** The constellation R: five star dots joined by lines, with a small gap between each line and its dots (same as ic_rohini_mark). */
const MARK_LINES = "M58.4,38.2H134.7M42.3,54.2V111.4M53.95,49.27L98.15,91.63M142.1,51.7L118.3,89.2M119.8,115.15L147.5,149.55";
const MARK_DOTS: [number, number, number][] = [[42.4, 38.2, 13], [150.7, 38.2, 13], [109.7, 102.7, 13], [42.2, 127.4, 13], [157.6, 162, 13]];

/** The constellation R. Square: give it a height (for example `h-7`). */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 200 200" aria-hidden data-logo="mark" className={cn("h-8 w-auto shrink-0", className)}>
      <path d={MARK_LINES} strokeWidth={4.2} className={stroke} />
      {MARK_DOTS.map(([cx, cy, r]) => (
        <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={r} className="fill-logo-dot" />
      ))}
    </svg>
  );
}

/** The full ROHINI AI logo with "Help your doctor help you" under it. */
export function LogoFull({ className }: { className?: string }) {
  return (
    <svg
      viewBox={LOGO.box.join(" ")}
      role="img"
      aria-label={`${BRAND.name}. ${BRAND.tagline}`}
      data-logo="full"
      className={cn("h-auto w-full", className)}
    >
      {LOGO.line.map((d) => (
        <path key={d} d={d} strokeWidth={LOGO.strokeWidth} className={stroke} />
      ))}
      {LOGO.ai.map((d) => (
        <path key={d} d={d} strokeWidth={LOGO.strokeWidth} className={strokeAi} />
      ))}
      {LOGO.dots.map(([cx, cy, r]) => (
        <circle key={`${cx}-${cy}`} cx={cx} cy={cy} r={r} className="fill-logo-dot" />
      ))}
      <path d={TAGLINE_PATH} className="fill-logo-tag" />
    </svg>
  );
}

/** The brand wordmark: "Rohini" in ink and "AI" in teal, set in Baloo 2. Sized by the parent's font size. */
export function Wordmark({ className }: { className?: string }) {
  const [first, ...rest] = BRAND.name.split(" ");
  return (
    <span data-wordmark className={cn("font-brand font-bold leading-none tracking-[0.02em] text-ink", className)}>
      {first} <span className="text-logo-ai">{rest.join(" ")}</span>
    </span>
  );
}

/** The top bar's logo: the R mark (28 px high) and the name, 8 px apart. */
export function Logo({ href = "/", className }: { href?: string; className?: string }) {
  return (
    <Link href={href} className={cn("inline-flex items-center gap-2 rounded-lg", className)} aria-label={`${BRAND.name} home`}>
      <LogoMark className="h-7" />
      <Wordmark className="text-2xl" />
    </Link>
  );
}
