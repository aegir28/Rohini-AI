"use client";

import { useState } from "react";
import { Copy, Share2 } from "lucide-react";
import { cn } from "@/lib/utils";

export type RecordRequestLine = { key: string; text: string };

/**
 * A list of records worth collecting (a missing scan image, a missing prescription, a test result not yet in the
 * records), with one action that puts the whole list as plain numbered lines on the clipboard, or through the
 * device's own share sheet when one is available. Never a diagnosis, never advice: each line only names a record.
 * The caller renders its own heading (an h2 or h3, whichever fits that screen's structure); this renders only the
 * intro line, the list and the action.
 */
export function RecordRequestList({
  intro,
  lines,
  copyLabel,
  copiedLabel,
  shareLabel,
  className,
}: {
  intro?: string;
  lines: RecordRequestLine[];
  copyLabel: string;
  copiedLabel: string;
  shareLabel: string;
  className?: string;
}) {
  const [copied, setCopied] = useState(false);
  const canShare = typeof navigator !== "undefined" && typeof navigator.share === "function";
  if (lines.length === 0) return null;
  const text = lines.map((l, i) => `${i + 1}. ${l.text}`).join("\n");

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(text);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      setCopied(false);
    }
  };
  const act = async () => {
    if (canShare) await navigator.share({ text }).catch(() => undefined);
    else await copy();
  };

  return (
    <div className={cn("space-y-3", className)} data-testid="record-requests">
      <div className="flex items-start justify-between gap-3">
        {intro ? <p className="text-sm text-muted-foreground">{intro}</p> : <span />}
        <button
          type="button"
          onClick={() => void act()}
          className="inline-flex min-h-11 shrink-0 items-center gap-1.5 rounded-full border border-foreground/40 px-4 text-sm font-medium transition-colors hover:bg-foreground/5"
        >
          {canShare ? <Share2 aria-hidden className="size-4" /> : <Copy aria-hidden className="size-4" />}
          {copied ? copiedLabel : canShare ? shareLabel : copyLabel}
        </button>
      </div>
      <ul className="surface space-y-2 p-4 text-base leading-snug sm:p-6">
        {lines.map((l) => (
          <li key={l.key} className="flex gap-3">
            <span aria-hidden className="mt-2.5 size-1.5 shrink-0 rounded-full bg-primary" />
            <span>{l.text}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

export function recordRequestLines(items: { text: string; kind: string }[]): RecordRequestLine[] {
  return items.map((it, i) => ({ key: `${it.kind}-${i}`, text: it.text }));
}
