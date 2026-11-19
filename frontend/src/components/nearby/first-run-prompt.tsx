"use client";

import { useEffect, useState } from "react";
import { usePathname, useRouter } from "next/navigation";
import { MapPin } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useAuth } from "@/features/auth/auth-context";
import { useUiLang } from "@/features/family/language";
import { TOUR_EVENT, tourSeen } from "@/components/help/first-run-tour";
import { MODE_EVENT, readStoredMode } from "@/features/role/role";
import { tn } from "@/i18n/nearby-text";

const ASKED_KEY = "rohini.nearbyAsked.v1";

function alreadyAsked(): boolean {
  try {
    return window.localStorage.getItem(ASKED_KEY) !== null;
  } catch {
    return true; // storage blocked: never nag on every visit
  }
}

function markAsked(): void {
  try {
    window.localStorage.setItem(ASKED_KEY, "1");
  } catch {
    /* nothing to do: the prompt just may show again */
  }
}

/**
 * Shown once, on Home, right after a person is signed in on a new install: a short reason to share location, then the
 * phone's own permission dialog (the Nearby screen asks for it as soon as it opens). "Not now" never shows it again;
 * Nearby stays one tap away in the menu.
 */
export function NearbyFirstRunPrompt() {
  const lang = useUiLang();
  const router = useRouter();
  const pathname = usePathname();
  const [show, setShow] = useState(false);
  const account = useAuth().user?.email ?? "";

  useEffect(() => {
    // Only once the person has said how they use the app (the chooser comes first), and never to a clinic or the owner.
    // ...and only after the quick tour is out of the way, so two cards never sit on top of each other.
    const check = () =>
      setShow(pathname.replace(/\/+$/, "") === "/home" && !alreadyAsked() && readStoredMode(account) === "patient" && tourSeen(account));
    check();
    window.addEventListener(MODE_EVENT, check);
    window.addEventListener(TOUR_EVENT, check);
    return () => {
      window.removeEventListener(MODE_EVENT, check);
      window.removeEventListener(TOUR_EVENT, check);
    };
  }, [pathname, account]);

  if (!show) return null;

  const allow = () => {
    markAsked();
    setShow(false);
    router.push("/nearby/?locate=1");
  };
  const later = () => {
    markAsked();
    setShow(false);
  };

  return (
    <div
      role="dialog"
      aria-labelledby="nearby-first-title"
      data-testid="nearby-first-run"
      className="fixed inset-x-3 bottom-3 z-50 mx-auto max-w-md space-y-3 rounded-2xl border bg-card p-5 shadow-xl"
    >
      <div className="flex items-center gap-3">
        <span className="grid size-11 shrink-0 place-items-center rounded-full bg-secondary text-secondary-foreground">
          <MapPin aria-hidden className="size-6" />
        </span>
        <h2 id="nearby-first-title" className="text-lg text-ink">{tn("nearby.firstTitle", {}, lang)}</h2>
      </div>
      <p className="text-base text-muted-foreground">{tn("nearby.firstBody", {}, lang)}</p>
      <div className="flex gap-3">
        <Button size="lg" className="h-12 flex-1 rounded-2xl" onClick={allow}>{tn("nearby.allow", {}, lang)}</Button>
        <Button size="lg" variant="outline" className="h-12 rounded-2xl" onClick={later}>{tn("nearby.notNow", {}, lang)}</Button>
      </div>
    </div>
  );
}
