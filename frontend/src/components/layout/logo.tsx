import Link from "next/link";
import { BRAND } from "@/config/brand";
import { cn } from "@/lib/utils";
import { LOGO, MARK, TAGLINE_PATH } from "./logo-geometry.generated";

/**
 * The Rohini AI logo, drawn from the same geometry as the Android vector drawables (design/brand/logo-geometry.mjs).
 * The colours come from the logo variables in globals.css (light and dark), and the drawing has no gradients, no ids,
 * no filter and no tint, so it always shows in its own colours and cannot fail to draw when another copy is hidden.
 */
const stroke = "fill-none stroke-logo-line [stroke-linecap:round] [stroke-linejoin:round]";
const strokeAi = "fill-none stroke-logo-ai [stroke-linecap:round] [stroke-linejoin:round]";

/** The R with its two dots. Keeps its 3:4 shape: give it a height (for example `h-7`) or a square box. */
export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox={`0 0 ${MARK.box[0]} ${MARK.box[1]}`} aria-hidden data-logo="mark" className={cn("h-8 w-auto shrink-0", className)}>
      <path d={MARK.line} strokeWidth={MARK.strokeWidth} className={stroke} />
      {MARK.dots.map(([cx, cy, r]) => (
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

/** The top bar's logo: the R mark (28 px high) and the name, 8 px apart. */
export function Logo({ href = "/", className }: { href?: string; className?: string }) {
  return (
    <Link href={href} className={cn("inline-flex items-center gap-2 rounded-lg", className)} aria-label={`${BRAND.name} home`}>
      <LogoMark className="h-7" />
      <span className="font-heading text-xl font-semibold tracking-tight text-ink">{BRAND.name}</span>
    </Link>
  );
}
