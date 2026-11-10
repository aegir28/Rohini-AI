"use client";

import { cn } from "@/lib/utils";

/** A pill switch with a round knob. A real button with role="switch", so it is announced as on or off. */
export function Switch({ checked, onCheckedChange, label, describedBy, className }: { checked: boolean; onCheckedChange: (on: boolean) => void; label: string; describedBy?: string; className?: string }) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      aria-describedby={describedBy}
      onClick={() => onCheckedChange(!checked)}
      className={cn(
        "relative inline-flex h-8 w-14 shrink-0 items-center rounded-full border-2 border-primary p-0.5 transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring",
        checked ? "bg-primary" : "bg-transparent",
        className,
      )}
    >
      <span aria-hidden className={cn("block size-5 rounded-full transition-transform motion-reduce:transition-none", checked ? "translate-x-6 bg-primary-foreground" : "translate-x-0 bg-primary")} />
    </button>
  );
}
