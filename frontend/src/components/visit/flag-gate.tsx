"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import { visitFlowEnabled } from "@/lib/visit-flow";

/** The new screens exist only while NEXT_PUBLIC_VISIT_FLOW_ENABLED is on. Off: nothing is drawn and the person is sent to Home. */
export function FlagGate({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const on = visitFlowEnabled();
  useEffect(() => {
    if (!on) router.replace("/home");
  }, [on, router]);
  return on ? <>{children}</> : null;
}
