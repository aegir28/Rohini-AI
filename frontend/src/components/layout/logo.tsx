import Link from "next/link";
import { BRAND } from "@/config/brand";
import { cn } from "@/lib/utils";

export function LogoMark({ className }: { className?: string }) {
  return (
    <svg viewBox="0 0 200 200" aria-hidden className={cn("size-8", className)}>
      <defs>
        <linearGradient id="aj-g" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#3fd6c8" />
          <stop offset="1" stopColor="#0b7f78" />
        </linearGradient>
        <linearGradient id="aj-s" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#fff" stopOpacity=".22" />
          <stop offset=".5" stopColor="#fff" stopOpacity="0" />
        </linearGradient>
      </defs>
      <rect width="200" height="200" rx="52" fill="url(#aj-g)" />
      <rect width="200" height="200" rx="52" fill="url(#aj-s)" />
      {/* A "J" for Jenny; the amber dot is the guiding point: preparation, not diagnosis */}
      <path d="M118 46V108A38 38 0 0 1 80 146A38 38 0 0 1 50 131" fill="none" stroke="#fff" strokeWidth="25" strokeLinecap="round" strokeLinejoin="round" />
      <circle cx="78" cy="52" r="13.5" fill="#ffc46b" />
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
