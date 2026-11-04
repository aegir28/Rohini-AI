"use client";

import { useEffect, useState } from "react";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { t as tt } from "@/i18n";

/**
 * The wait for a review. A soft heartbeat line crosses the screen, turns into chart bars, the bars become dashboard
 * cards, and the loop begins again. No steps, no percentages, no timer and nothing about errors. With reduced motion
 * it is a single soft pulse. Colours come from the theme, so it is right in light and dark.
 */
type Phase = "ecg" | "bars" | "cards";
const ORDER: Phase[] = ["ecg", "bars", "cards"];
const HOLD: Record<Phase, number> = { ecg: 3200, bars: 2300, cards: 2500 };

const ECG = "M0 62 L70 62 L84 62 L94 40 L104 86 L116 14 L130 74 L140 62 L200 62 L214 62 L224 46 L234 78 L246 30 L258 68 L268 62 L400 62";
const BARS = [34, 58, 44, 76, 52, 88, 64];

export function ReviewAnimation({ ready = false }: { ready?: boolean }) {
  const reduced = useReducedMotion();
  const [phase, setPhase] = useState<Phase>("ecg");

  useEffect(() => {
    if (reduced || ready) return;
    const t = setTimeout(() => setPhase((p) => ORDER[(ORDER.indexOf(p) + 1) % ORDER.length]), HOLD[phase]);
    return () => clearTimeout(t);
  }, [phase, reduced, ready]);

  const shown: Phase = ready ? "cards" : phase;

  return (
    <div className="flex flex-col items-center gap-5 py-8" data-testid="review-animation">
      <div aria-hidden className="relative h-44 w-full max-w-md overflow-hidden rounded-2xl bg-[#14171c] sm:h-52" style={{ boxShadow: "inset 0 0 60px rgba(46,196,182,0.08)" }}>
        {reduced ? (
          <div className="grid size-full place-items-center">
            <motion.span className="size-10 rounded-full bg-[#2ec4b6]/70" animate={{ scale: [1, 1.25, 1], opacity: [0.6, 1, 0.6] }} transition={{ duration: 2.4, repeat: Infinity, ease: "easeInOut" }} />
          </div>
        ) : (
          <AnimatePresence mode="wait">
            {shown === "ecg" && (
              <motion.svg key="ecg" viewBox="0 0 400 124" className="absolute inset-0 size-full" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0, transition: { duration: 0.35 } }}>
                <path d="M0 62 L400 62" stroke="#2e3640" strokeWidth={1} strokeDasharray="3 6" fill="none" />
                <motion.path d={ECG} fill="none" stroke="#2ec4b6" strokeWidth={3} strokeLinecap="round" strokeLinejoin="round" style={{ filter: "drop-shadow(0 0 6px rgba(46,196,182,0.55))" }} initial={{ pathLength: 0 }} animate={{ pathLength: 1 }} transition={{ duration: 2.8, ease: [0.22, 1, 0.36, 1] }} />
                <motion.circle r={5} fill="#2ec4b6" style={{ filter: "drop-shadow(0 0 8px rgba(46,196,182,0.8))" }} initial={{ cx: 0, cy: 62, opacity: 1 }} animate={{ cx: 400, opacity: [1, 1, 0] }} cy={62} transition={{ duration: 2.8, ease: "easeInOut" }} />
              </motion.svg>
            )}
            {shown === "bars" && (
              <motion.svg key="bars" viewBox="0 0 400 124" className="absolute inset-0 size-full" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0, transition: { duration: 0.35 } }}>
                {BARS.map((h, i) => (
                  <motion.rect key={i} x={48 + i * 44} width={26} rx={7} fill={i % 3 === 1 ? "#7fa7e8" : "#2ec4b6"} initial={{ y: 62, height: 2, opacity: 0.4 }} animate={{ y: 110 - h, height: h, opacity: 1 }} transition={{ delay: i * 0.1, duration: 0.6, ease: [0.22, 1, 0.36, 1] }} />
                ))}
              </motion.svg>
            )}
            {shown === "cards" && (
              <motion.div key="cards" className="absolute inset-0 grid grid-cols-2 gap-3 p-4 sm:grid-cols-4" initial={{ opacity: 0 }} animate={ready ? { opacity: 0, scale: 1.06 } : { opacity: 1 }} exit={{ opacity: 0, transition: { duration: 0.35 } }} transition={{ duration: ready ? 0.7 : 0.3 }}>
                {[0, 1, 2, 3].map((i) => (
                  <motion.div key={i} className="rounded-2xl bg-[#232a33] p-3" initial={{ opacity: 0, y: 16, scale: 0.9 }} animate={{ opacity: 1, y: 0, scale: 1 }} transition={{ delay: i * 0.08, duration: 0.5, ease: [0.22, 1, 0.36, 1] }}>
                    <span className="block h-2 w-8 rounded-full bg-[#7f8894]/50" />
                    <span className="mt-3 block h-4 w-3/4 rounded-full bg-[#2ec4b6]/70" />
                    <span className="mt-2 block h-2 w-1/2 rounded-full bg-[#7f8894]/30" />
                  </motion.div>
                ))}
              </motion.div>
            )}
          </AnimatePresence>
        )}
      </div>
      <p role="status" className="flex items-center gap-2 text-muted-foreground">
        <motion.span aria-hidden className="size-2 rounded-full bg-[#2ec4b6]" animate={reduced ? undefined : { opacity: [0.35, 1, 0.35], scale: [0.9, 1.15, 0.9] }} transition={{ duration: 2, repeat: Infinity, ease: "easeInOut" }} />
        {tt("anim.preparing")}
      </p>
    </div>
  );
}
