"use client";

import { Suspense } from "react";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { NearbyCare } from "@/components/nearby/nearby-care";
import { PageHeader } from "@/components/layout/page-header";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";
import { tn } from "@/i18n/nearby-text";

function Body() {
  const lang = useUiLang();
  const params = useSearchParams();
  // Coming from a finished case ("Send this to a clinic near me"): the case and its run ride along to each clinic's request form.
  const caseId = params.get("case");
  const runId = params.get("run");
  const pick = caseId && runId ? { caseId, runId } : undefined;
  return (
    <>
      <PageHeader title={tn("nearby.title", {}, lang)} description={tn("nearby.intro", {}, lang)} />
      <NearbyCare pick={pick} />
      <p className="mt-6 text-sm">
        <Link href="/appointments" className="font-medium text-primary hover:underline" data-testid="my-appointments-link">
          {tap("appt.mineTitle", {}, lang)}
        </Link>
      </p>
      <p className="mt-3 text-sm">
        <Link href="/send" className="font-medium text-primary hover:underline" data-testid="have-clinic-code">
          {tn("nearby.haveCode", {}, lang)}
        </Link>
      </p>
    </>
  );
}

/** /nearby: tied-up hospitals, clinics and labs near the account, nearest first. A standalone screen reached
 * from the sidebar, so it never competes with the Home chat box. */
export default function NearbyPage() {
  return (
    <Suspense fallback={null}>
      <Body />
    </Suspense>
  );
}
