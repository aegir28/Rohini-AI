"use client";

import { Gate } from "@/v2/ui/gate";
import { AppShell } from "@/v2/ui/shell";

/** Everything behind the gates: signed in, consent given, tutorial seen and a profile chosen. */
export default function AppLayout({ children }: { children: React.ReactNode }) {
  return (
    <Gate page="app">
      <AppShell>{children}</AppShell>
    </Gate>
  );
}
