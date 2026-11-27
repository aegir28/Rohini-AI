"use client";

import Link from "next/link";
import { CalendarCheck } from "lucide-react";
import { buttonVariants } from "@/components/ui/button";
import type { Lang } from "@/domain/case-report";
import { ta } from "@/i18n/app-text";
import { cn } from "@/lib/utils";
import { visitFlowEnabled } from "@/lib/visit-flow";

/**
 * Where "Book another doctor" leads. TODAY it opens the existing flow: nearby clinics, then a request. The next
 * phase (slot booking) changes ONLY this function, so every result screen is re-pointed in one place.
 * With no run id the clinics list still opens, but the case is not attached to the request.
 */
export function bookDoctorHref(caseId: string, runId?: string | null, visitFlow: boolean = visitFlowEnabled()): string {
  // Visit Flow v2 (flag NEXT_PUBLIC_VISIT_FLOW_ENABLED): the new booking flow. Off: the existing nearby-then-request flow.
  if (visitFlow) return runId ? `/book/?case=${encodeURIComponent(caseId)}&run=${encodeURIComponent(runId)}` : "/book/";
  if (!runId) return "/nearby/";
  return `/nearby/?case=${encodeURIComponent(caseId)}&run=${encodeURIComponent(runId)}`;
}

/** The ONE booking button of the patient's result screens (the chat result and /cases/{id}/report). */
export function BookDoctorButton({ caseId, runId, lang, className }: { caseId: string; runId?: string | null; lang: Lang; className?: string }) {
  return (
    <Link
      href={bookDoctorHref(caseId, runId)}
      data-testid="book-doctor"
      className={cn(buttonVariants({ size: "lg" }), "h-14 w-full rounded-2xl text-base sm:w-auto", className)}
    >
      <CalendarCheck aria-hidden className="size-5" /> {ta("report.book", {}, lang)}
    </Link>
  );
}
