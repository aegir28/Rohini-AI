"use client";

import { useId, useSyncExternalStore } from "react";
import { Checkbox } from "@/components/ui/checkbox";
import { Label } from "@/components/ui/label";

/**
 * The demo accepts FICTIONAL information only. Before any file can be chosen, the person confirms that what they add
 * is fictional and contains no real medical record or personal health information. The confirmation lasts for the
 * browser session (sessionStorage, best effort) and is shared by every place that can add files, so confirming once
 * unlocks them all. It is a safeguard on top of the sign-up consent and the persistent demo notice, not a replacement.
 */
export const FICTIONAL_ACK_TEXT =
  "I confirm that everything I add here is fictional. I will not upload real medical records or personal health information.";
export const FICTIONAL_ACK_KEY = "sevoai.fictional-ack";

let acked = false;
const listeners = new Set<() => void>();

function readStored(): boolean {
  try {
    return typeof window !== "undefined" && window.sessionStorage.getItem(FICTIONAL_ACK_KEY) === "1";
  } catch {
    return false;
  }
}

export function setFictionalAck(value: boolean) {
  acked = value;
  try {
    if (typeof window !== "undefined") {
      if (value) window.sessionStorage.setItem(FICTIONAL_ACK_KEY, "1");
      else window.sessionStorage.removeItem(FICTIONAL_ACK_KEY);
    }
  } catch {
    /* storage may be unavailable; the confirmation then lasts until the page is reloaded */
  }
  listeners.forEach((l) => l());
}

const subscribe = (l: () => void) => {
  listeners.add(l);
  return () => listeners.delete(l);
};
const snapshot = () => acked || readStored();

/** True once the person has confirmed that what they add is fictional. */
export function useFictionalAck(): boolean {
  return useSyncExternalStore(subscribe, snapshot, () => acked); // on the server nothing is confirmed (acked is false)
}

/** The confirmation checkbox. Rendered only while the confirmation is missing. */
export function FictionalAckCheckbox({ compact = false }: { compact?: boolean }) {
  const id = useId();
  const ok = useFictionalAck();
  if (ok) return null;
  return (
    <div
      role="group"
      aria-label="Fictional information only"
      className={compact ? "flex items-start gap-2 px-2 pb-1 text-left" : "flex items-start gap-3 rounded-2xl bg-secondary/60 p-4 text-left"}
    >
      <Checkbox id={id} checked={false} onCheckedChange={(v) => v === true && setFictionalAck(true)} className="mt-0.5" />
      <Label htmlFor={id} className="block text-sm font-normal leading-relaxed">
        {FICTIONAL_ACK_TEXT}
      </Label>
    </div>
  );
}
