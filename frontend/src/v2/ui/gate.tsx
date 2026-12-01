"use client";

import { useRouter } from "next/navigation";
import { useEffect, type ReactNode } from "react";
import { redirectFor, type Gate as GateName } from "../lib/gates";
import { useAccount } from "../state/account";
import { Btn, Mark } from "./kit";

/** Client-side replace (works in the website and the static phone-app export alike). */
export function Redirect({ to }: { to: string }) {
  const router = useRouter();
  useEffect(() => {
    router.replace(to);
  }, [router, to]);
  return <Loading />;
}

export function Loading({ label = "Loading" }: { label?: string }) {
  return (
    <div className="grow col center" style={{ alignItems: "center", justifyContent: "center" }} role="status" aria-label={label}>
      <div className="docfloat">
        <Mark size={64} />
      </div>
    </div>
  );
}

/**
 * Keeps people on the right step. `page` is the onboarding step this page belongs to, or "app" for everything behind the
 * gates. Someone who has not finished sign-in, consent, the tutorial or the profile picker is sent to the first one they
 * still owe, and someone who has finished a step is not shown it again.
 */
export function Gate({ page, children }: { page: GateName | "app"; children: ReactNode }) {
  const { gate, error, retry } = useAccount();
  const router = useRouter();
  const target = redirectFor(page, gate);
  useEffect(() => {
    if (target) router.replace(target);
  }, [target, router]);
  if (error && gate === "loading") {
    return (
      <div className="grow col center" style={{ alignItems: "center", justifyContent: "center", gap: 14, padding: 24 }}>
        <p role="alert" className="muted">{error}</p>
        <Btn kind="gold" onClick={retry}>Try again</Btn>
      </div>
    );
  }
  if (gate === "loading" || target) return <Loading />;
  return <>{children}</>;
}
