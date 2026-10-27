import Link from "next/link";
import { BRAND } from "@/config/brand";
import { cn } from "@/lib/utils";

export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 1024 1024" aria-hidden className={cn("size-8", className)}>
      <defs>
        <linearGradient id="ra-bg" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#2B2F7A" />
          <stop offset=".55" stopColor="#171A4A" />
          <stop offset="1" stopColor="#0B0D26" />
        </linearGradient>
        <radialGradient id="ra-glow" cx=".78" cy=".24" r=".6">
          <stop offset="0" stopColor="#FF8A5B" stopOpacity=".32" />
          <stop offset="1" stopColor="#FF8A5B" stopOpacity="0" />
        </radialGradient>
        <linearGradient id="ra-r" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#FFFFFF" />
          <stop offset="1" stopColor="#7FF0E0" />
        </linearGradient>
        <linearGradient id="ra-star" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#FFE29A" />
          <stop offset=".5" stopColor="#FFB45E" />
          <stop offset="1" stopColor="#FF6B4A" />
        </linearGradient>
      </defs>
      <rect width="1024" height="1024" rx="232" fill="url(#ra-bg)" />
      <rect width="1024" height="1024" rx="232" fill="url(#ra-glow)" />
      {/* The five stars of the Rohini nakshatra, faint */}
      <path d="M190 780L300 880L470 850L560 920L700 870" fill="none" stroke="#8E95FF" strokeOpacity=".32" strokeWidth="5" strokeLinecap="round" />
      <g fill="#C9CEFF" fillOpacity=".75">
        <circle cx="190" cy="780" r="11" />
        <circle cx="300" cy="880" r="9" />
        <circle cx="470" cy="850" r="12" />
        <circle cx="560" cy="920" r="8" />
        <circle cx="700" cy="870" r="10" />
      </g>
      {/* An "R" for Rohini; the star is the guiding point: preparation, not diagnosis */}
      <path d="M330 760V290H520A135 135 0 0 1 520 560H330M500 560L690 760" fill="none" stroke="url(#ra-r)" strokeWidth="88" strokeLinecap="round" strokeLinejoin="round" />
      <g transform="translate(40 -26)">
        <path d="M742 150C752 238 778 264 866 274C778 284 752 310 742 398C732 310 706 284 618 274C706 264 732 238 742 150Z" fill="url(#ra-star)" />
        <circle cx="742" cy="274" r="30" fill="#FFF6DC" />
      </g>
    </svg>
  );
}

export function Logo({ href = "/", className }: { href?: string; className?: string }) {
  return (
    <Link href={href} className={cn("inline-flex items-center gap-2.5 rounded-lg", className)} aria-label={`${BRAND.name} home`}>
      <LogoMark />
      <span className="font-heading text-xl font-semibold tracking-tight text-ink">{BRAND.name}</span>
    </Link>
  );
}
