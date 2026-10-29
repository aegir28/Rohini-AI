"use client";

import { SafetyButton } from "./safety-sheet";

/** The safety button for screens that have no header of their own (sign in, sign up, the terms and privacy pages in the app). */
export function SafetyBar() {
  return (
    <div className="fixed right-1 top-[max(0.25rem,env(safe-area-inset-top))] z-[60]" data-no-print>
      <SafetyButton className="bg-background/90 backdrop-blur" />
    </div>
  );
}
