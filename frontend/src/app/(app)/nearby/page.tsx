"use client";

import Link from "next/link";
import { NearbyCare } from "@/components/nearby/nearby-care";
import { PageHeader } from "@/components/layout/page-header";
import { useUiLang } from "@/features/family/language";
import { tap } from "@/i18n/appointments-text";
import { tn } from "@/i18n/nearby-text";

/** /nearby: tied-up hospitals, clinics and labs near the account, nearest first. A standalone screen reached
 * from the sidebar, so it never competes with the Home chat box. */
export default function NearbyPage() {
  const lang = useUiLang();
  return (
    <>
      <PageHeader title={tn("nearby.title", {}, lang)} description={tn("nearby.intro", {}, lang)} />
      <NearbyCare />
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
