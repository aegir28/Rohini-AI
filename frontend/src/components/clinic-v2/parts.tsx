"use client";

import type { Lang } from "@/domain/case-report";
import type { ClinicBooking, VisitStatus } from "@/domain/visit-clinic";
import { ApiError } from "@/lib/api/http/client";
import { firstName } from "@/lib/visit-clinic/logic";
import { tvc } from "@/i18n/visit-clinic-text";
import { cn } from "@/lib/utils";

/** Minimum tap target: 44 px, as on every clinic button. */
export const TAP = "min-h-11";
export const inputClass = "block h-11 w-full rounded-xl border bg-card px-3 text-base";

/** The message for a failed action. A 404 means the request is no longer in that state (answered or expired). */
export function errorKey(e: unknown): string {
  if (e instanceof ApiError) {
    const reason = typeof e.details?.reason === "string" ? e.details.reason : "";
    if (reason === "slot_unavailable") return "vc.err.taken";
    if (reason === "last_owner") return "vc.err.lastOwner";
    if (reason === "too_many_members") return "vc.err.tooMany";
    if (e.status === 403) return "vc.err.forbidden";
    if (e.status === 404) return "vc.err.gone";
  }
  if (e instanceof Error) {
    if (e.message === "last_owner") return "vc.err.lastOwner";
    if (e.message === "FORBIDDEN") return "vc.err.forbidden";
    if (e.message === "NOT_FOUND") return "vc.err.gone";
  }
  return "vc.err.generic";
}
export const isGone = (e: unknown) => errorKey(e) === "vc.err.gone";

const TONE: Partial<Record<VisitStatus, string>> = {
  requested: "bg-primary text-primary-foreground",
  confirmed: "bg-secondary text-secondary-foreground",
  proposed_other_time: "bg-secondary text-secondary-foreground",
  declined: "bg-destructive/10 text-destructive",
  cancelled_by_patient: "bg-destructive/10 text-destructive",
  cancelled_by_clinic: "bg-destructive/10 text-destructive",
  expired: "bg-destructive/10 text-destructive",
};
export function StatusBadge({ status, lang }: { status: VisitStatus; lang: Lang }) {
  return <span className={cn("rounded-full px-2.5 py-0.5 text-sm font-medium", TONE[status] ?? "bg-secondary text-secondary-foreground")}>{tvc(`vc.status.${status}`, {}, lang)}</span>;
}

/** "Asha, 41 years, Female": only what the patient ticked. */
export function patientLine(b: ClinicBooking, lang: Lang): string {
  const parts = [firstName(b.patientName), b.patientAge !== undefined ? tvc("vc.age", { n: b.patientAge }, lang) : undefined, b.patientSex ? tvc(`vc.sex.${b.patientSex}`, {}, lang) : undefined].filter(Boolean);
  return parts.length ? parts.join(", ") : tvc("vc.aPatient", {}, lang);
}

export function Message({ kind, children }: { kind: "ok" | "error"; children: React.ReactNode }) {
  return (
    <p role={kind === "error" ? "alert" : "status"} className={cn("rounded-xl px-3 py-2 text-sm", kind === "error" ? "bg-destructive/10 text-destructive" : "bg-secondary text-secondary-foreground")}>
      {children}
    </p>
  );
}

export function Section({ title, children, id }: { title: string; children: React.ReactNode; id?: string }) {
  return (
    <section className="space-y-3" aria-labelledby={id}>
      <h2 id={id} className="font-heading text-lg text-ink">
        {title}
      </h2>
      {children}
    </section>
  );
}
