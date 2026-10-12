"use client";

import { useEffect, useState } from "react";
import { cn } from "@/lib/utils";

/** The top bar: clear over the page at the top, a blurred card surface once the page has scrolled. */
export function ScrollHeader({ className, children }: { className?: string; children: React.ReactNode }) {
  const [scrolled, setScrolled] = useState(false);
  useEffect(() => {
    const on = () => setScrolled(window.scrollY > 8);
    on();
    window.addEventListener("scroll", on, { passive: true });
    return () => window.removeEventListener("scroll", on);
  }, []);
  return (
    <header data-scrolled={scrolled} className={cn("transition-colors duration-200", scrolled ? "bg-card/85 backdrop-blur-md" : "bg-transparent", className)}>
      {children}
    </header>
  );
}
