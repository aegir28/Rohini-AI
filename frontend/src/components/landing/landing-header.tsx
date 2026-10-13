"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { LogoMark } from "@/components/layout/logo";
import { BRAND } from "@/config/brand";
import { cn } from "@/lib/utils";
import { CTA_HREF, CTA_LABEL } from "./content";

/** A pill menu: clear at the top, frosted glass once the page scrolls. The "Start your review" button is always in it. */
export function LandingHeader() {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 24);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);
  return (
    <header className="fixed inset-x-0 top-8 z-50 flex justify-center px-3 pt-2 sm:px-6 sm:pt-3">
      <div
        data-scrolled={scrolled}
        className={cn(
          "flex w-full max-w-4xl items-center justify-between gap-2 rounded-full border py-1.5 pl-3 pr-1.5 transition-[background-color,border-color,backdrop-filter] duration-500 sm:pl-5",
          scrolled ? "border-white/15 bg-[#14171c]/55 backdrop-blur-xl" : "border-transparent bg-transparent",
        )}
      >
        <Link href="/" className="flex items-center gap-2 rounded-full" aria-label={`${BRAND.name} home`}>
          <LogoMark className="size-7" />
          <span className="font-heading text-lg font-medium tracking-tight text-[#eceff3]">{BRAND.name}</span>
        </Link>
        <nav aria-label="Primary" className="flex items-center gap-1 sm:gap-2">
          <Link href="/#how-it-works" className="hidden rounded-full px-3 py-2 text-sm text-[#eceff3]/80 transition-colors hover:text-white md:block">
            How it works
          </Link>
          <Link href="/#safety" className="hidden rounded-full px-3 py-2 text-sm text-[#eceff3]/80 transition-colors hover:text-white md:block">
            Safety
          </Link>
          <Link href="/login" className="rounded-full px-3 py-2 text-sm text-[#eceff3]/80 transition-colors hover:text-white">
            Sign in
          </Link>
          <Link href={CTA_HREF} className="landing-btn px-4 py-2 text-sm sm:px-5">
            {CTA_LABEL}
          </Link>
        </nav>
      </div>
    </header>
  );
}
